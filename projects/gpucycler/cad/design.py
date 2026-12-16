"""Electrical design checks for both boards. boards.py calls these and writes the results to the build's report.

Every part value comes from its spec (spec.dim); the GPU-side figures the prototype is there to measure (a card's
input capacitance, its load during the soft start) are allowances, named here and marked so in the report.
"""

from __future__ import annotations

import math

from hwkit import spec

from footprints import lib_part

# Allowances until the prototype measures them (docs/bringup.md, questions 4 and 6).
CARD_INPUT_C = 0.010  # F: the largest card input capacitance assumed on one lane
V_IN_MAX = 12.6  # V: the PSU's 12 V at its +5 % limit (ATX 3.x)
V_IN_NOM = 12.0
AMBIENT_C = 45.0  # board air: under the deck in a summer garage rack (allowance)
PLATEAU_V = 3.5  # P-FET gate plateau during the soft start: VGS(th) max plus margin for the inrush current (allowance)
PUMP_HOLD_V = 2.3  # dead-man pump's hold voltage while pumping from a 3.3 V pin (two Schottky drops and the pump's sag)
VBE_ON = 0.6  # V: a 2N3904's base turns off below this
LDO_IN_MAX = V_IN_MAX


def check_proto(b, lanes) -> dict:
    fet = spec.get("vishay-sup60061el")
    pnp, npn = spec.get("onsemi-2n3906"), spec.get("onsemi-2n3904")
    r_g = spec.dim("yageo-cfr-25jb-52-100k", "resistance")
    r_be = r_b = r_base = r_g
    c_gd = spec.dim("tdk-fg18x7r1h104k", "capacitance")
    c_hold = spec.dim("tdk-fg18x7r1e105k", "capacitance")
    r_dis = spec.dim("vishay-pr03-220r", "resistance")
    hall = spec.get("allegro-acs773lcb-050b-pff")
    out = {"allowances": {"card_input_capacitance_f": CARD_INPUT_C, "ambient_c": AMBIENT_C, "gate_plateau_v": PLATEAU_V,
                          "pump_hold_v": PUMP_HOLD_V}}
    # Gate: pulled to ground, so VGS = -VIN.
    assert V_IN_MAX < fet.dim("vgs_max"), "P-FET gate over its VGS rating"
    # Soft start: the gate falls through R_G while C_gd (drain to gate) holds the output's slope.
    slope = (V_IN_NOM - PLATEAU_V) / (r_g * c_gd)  # V/s
    ramp = V_IN_NOM / slope
    inrush = CARD_INPUT_C * slope
    soa_j = 0.5 * V_IN_NOM * inrush * ramp  # energy in the FET over the ramp (linear ramp into a capacitor)
    assert 0.005 < ramp < 0.1, ("soft start outside 5-100 ms", ramp)
    lanes_out = {}
    for ln in lanes:
        tag = ln["tag"]
        fuse = spec.get(b.notes[f"F{ln['n']}"])
        amps = {"G": 12.5, "R": 6.5}[tag]
        p_fet = amps**2 * fet.dim("rds_on_max") * fet.dim("rds_on_hot_factor")
        tj = AMBIENT_C + p_fet * fet.dim("r_theta_ja")
        assert tj < 125.0, (tag, "P-FET junction too hot", tj)
        derated = {"littelfuse-0287020": 15.0, "littelfuse-0287010": 8.0}[fuse.id]  # 65 C column of the fuse's derating table
        assert amps <= derated, (tag, "fuse below the lane's current after derating")
        i2t = inrush**2 * ramp
        assert i2t < 0.1 * fuse.dim("melting_i2t"), (tag, "soft-start inrush near the fuse's melting I2t")
        assert amps * 3 < hall.dim("range"), (tag, "Hall range below three times the lane current (the CEM peak ratio)")
        tau = r_dis * CARD_INPUT_C
        t_discharge = tau * math.log(V_IN_MAX / 0.5)
        i_dis = V_IN_MAX / r_dis
        ib_dis = (3.3 - npn.dim("vbe_sat_50ma")) / spec.dim("yageo-cfr-25jb-52-1k", "resistance")
        assert i_dis < 0.05 * 1.2 and ib_dis * 60 > i_dis, (tag, "discharge transistor not saturated (hFE 60 at 50 mA)")
        lanes_out[tag] = {"amps": amps, "fuse": fuse.id, "fuse_derated_a": derated, "pfet_w": round(p_fet, 2), "pfet_tj_c": round(tj, 1),
                          "inrush_i2t_a2s": round(i2t, 3), "fuse_melting_i2t_a2s": fuse.dim("melting_i2t"),
                          "discharge": {"peak_a": round(i_dis, 3), "peak_w": round(i_dis * V_IN_MAX, 2), "tau_s": round(tau, 2),
                                        "to_0v5_s": round(t_discharge, 1)},
                          "hall_v_at_lane_a": round(hall.dim("sensitivity") * amps, 3)}
    # OFF chain: PNP base current, NPN collector current and the pump's drive.
    ib_pnp = (V_IN_MAX - 0.7) / r_b
    i_npn = ib_pnp + 0.7 / r_be
    ib_npn = (PUMP_HOLD_V - 0.7) / r_base
    assert ib_npn * 70 > 3 * i_npn, "NPN base drive under three times what its collector needs (hFE 70 at 1 mA)"
    i_gate_off = ib_pnp * pnp.dim("hfe_min_1ma")
    t_off = (c_gd + fet.dim("ciss")) * V_IN_NOM / i_gate_off
    # Release: the hold capacitor discharges through both NPN bases once the pump stops.
    i_hold = 2 * ib_npn
    t_release = c_hold * (PUMP_HOLD_V - VBE_ON) / i_hold
    assert 0.01 < t_release < 0.2, ("dead-man release outside 10-200 ms", t_release)
    # The hold-sense resistor can't turn the OFF chain on: a GPIO driven high through it into the two base resistors.
    r_sense = spec.dim("yageo-cfr-25jb-52-1m", "resistance")
    v_sense = 3.3 * (r_base / 2) / (r_sense + r_base / 2)
    assert v_sense < VBE_ON, ("the hold-sense resistor can turn the lanes off", v_sense)
    # Thermal spokes (docs/pcb.md): each lane-current pad's spokes, all together, at least the IPC-2152 width its share
    # of the lane current needs at a 10 C rise; DRC holds every such pad to proto.LANE_PAD_SPOKES resolved spokes.
    from hwkit.pcb import ipc

    import proto

    spokes = []
    for p in proto.lane_pads(b, lanes):
        amps = proto.LANE_AMPS[p["lane"]] / p["pads"]
        need = ipc.ipc2152_width(amps, b.copper_oz[p["layer"]], rise_c=10.0)
        have = p["spokes"] * p["spoke"]
        assert have >= need, (p, "spokes narrower than the pad's current needs", have, need)
        if p["ref"].startswith(("J", "P")):
            assert amps <= spec.dim("molex-455860005", "contact_current"), (p, "pin current over the PCIe contact rating")
        spokes.append({**p, "amps_per_pad": round(amps, 2), "spoke_total_mm": round(have, 2), "ipc2152_width_mm": round(need, 2)})
    out.update({"spokes": spokes, "soft_start": {"slope_v_per_ms": round(slope / 1000, 3), "ramp_ms": round(ramp * 1000, 1),
                               "inrush_a_at_card_c": round(inrush, 2), "pfet_ramp_energy_j": round(soa_j, 3)},
                "off_chain": {"pnp_base_ma": round(ib_pnp * 1000, 3), "npn_collector_ma": round(i_npn * 1000, 3),
                              "npn_base_ua": round(ib_npn * 1e6, 1), "gate_pull_up_ma_min": round(i_gate_off * 1000, 2),
                              "turn_off_ms": round(t_off * 1000, 3)},
                "dead_man": {"hold_v": PUMP_HOLD_V, "release_ms": round(t_release * 1000, 1)},
                "lanes": lanes_out,
                "adc": {"vout_divider_reads_v_at_12v6": round(V_IN_MAX * 10 / 110, 3),
                        "hall_zero_v": 1.65, "hall_full_scale_v": [round(1.65 - hall.dim("sensitivity") * 50, 2),
                                                                   round(1.65 + hall.dim("sensitivity") * 50, 2)]},
                "supply_3v3_ma": round(30 + 2 * hall.dim("supply_current") * 1000, 1)})
    return out


# PCIe CEM add-in card power excursion limits (Intel ATX 3.1 design guide 336521 rev 2.1a, Table 3-1): the ratio R of
# the average power over any interval T to the card's maximum sustained power.
def cem_ratio(t_s: float, slot: bool = False) -> float:
    """Total card power (cards over 75 W, the 12V-2x6 lead), or the slot's 12 V (the riser lane) with slot=True."""
    t_us = t_s * 1e6
    if t_us <= 100:
        return 2.5 if slot else 3.0
    if t_us >= 1e6:
        return 1.0
    return (3.25 - 0.1628 * math.log(t_us)) if slot else (4.0 - 0.2171 * math.log(t_us))


TOL_R = 0.01  # the RC0603FR resistors' tolerance (yageo-rc0603fr-07 part.toml)
V3V3 = (3.3 * 0.98, 3.3 * 1.02)  # the regulator's output band, an allowance until its accuracy is read from the spec
SLOT_12V_A = 5.5  # PCIe CEM: the slot's 12 V current for a 75 W card
RISER_3V3_A = 1.0  # allowance: the riser's own 3.3 V converter's input current at 12 V
HOLD_V = 2.4  # allowance: the dead-man pump's hold voltage from a 3.3 V GPIO through two Schottky drops


def check_product(b, info) -> dict:
    import product

    e = lib_part("ti-tps259850rqpr")
    r = {}
    viref = (e.dim("iiref_min") * product.RIREF * (1 - TOL_R), e.dim("iiref") * product.RIREF, e.dim("iiref_max") * product.RIREF * (1 + TOL_R))
    assert e.dim("viref_min") <= viref[0] and viref[2] <= e.dim("viref_max"), ("VIREF outside the eFuse's range", viref)
    t_blank = (product.C_ITIMER * 0.9 * e.dim("itimer_dv_min") / e.dim("itimer_current_max"),
               product.C_ITIMER * 1.1 * e.dim("itimer_dv_max") / e.dim("itimer_current_min"))  # 10 % X7R capacitor
    rated = {"P12": product.LANE_AMPS["P"], "P8": product.LANE_AMPS["S"], "S": product.LANE_AMPS["S"], "R": SLOT_12V_A + RISER_3V3_A}
    lanes = {}
    for name, ln in product.LANES.items():
        n, rimon, rilim = ln["n"], ln["rimon"], ln["rilim"]
        iocp = (viref[0] / (e.dim("gimon_max") * rimon * (1 + TOL_R)), viref[1] / (e.dim("gimon") * rimon),
                viref[2] / (e.dim("gimon_min") * rimon * (1 - TOL_R)))
        assert abs(rilim - 1.1 * n * rimon / 3) / (1.1 * n * rimon / 3) < 0.02, (name, "RILIM off SLVSGG3A equation 20")
        assert e.dim("iocp_range_min") <= iocp[0] / n and iocp[2] / n <= e.dim("iocp_range_max"), (name, "IOCP per device out of range")
        a = rated[name]
        slot = name == "R"
        excursion_long = a * cem_ratio(t_blank[0], slot)  # the largest compliant average over the shortest blanking time
        spike = a * cem_ratio(100e-6, slot)  # the largest compliant 100 us peak
        if name == "R":
            excursion_long = SLOT_12V_A * cem_ratio(t_blank[0], True) + RISER_3V3_A
            spike = SLOT_12V_A * cem_ratio(100e-6, True) + RISER_3V3_A
        fast = e.dim("scalable_fast_trip_min") * iocp[0]
        assert iocp[0] > excursion_long, (name, "breaker below a compliant excursion longer than its blanking time", iocp[0], excursion_long)
        assert fast > spike, (name, "fast trip below the compliant 100 us peak", fast, spike)
        fixed = e.dim("fast_trip_primary_min")  # per device: the stack shares a spike equally
        assert spike / n < fixed, (name, "the fixed fast trip below the peak per device")
        # Soft start into the card's input capacitance, shared by the stack.
        sr = e.dim("dvdt_constant") / product.C_DVDT  # V/s
        inrush = CARD_INPUT_C * sr
        t_ss = V_IN_MAX / sr
        p_ramp = 0.5 * V_IN_MAX * inrush / n  # average power per device over the ramp
        soa = p_ramp * math.sqrt(t_ss)
        assert soa < e.dim("soa"), (name, "soft start beyond the eFuse's SOA", soa)
        assert t_ss < e.dim("t_startup_timeout") and inrush < iocp[0], (name, "soft start too slow or its inrush trips the breaker")
        # Quick output discharge: down to the foldback voltage at the minimum sink current of the lane's devices.
        t_qod = CARD_INPUT_C * (V_IN_MAX - e.dim("vfb_max")) / (n * e.dim("iqod_min"))
        heat = (a / n) ** 2 * e.dim("ron_max_hot")
        tj = AMBIENT_C + heat * e.dim("theta_ja")
        assert tj < e.dim("tj_max") - 25, (name, "eFuse junction too hot at the lane's rating", tj)
        lanes[name] = {"devices": n, "rimon_ohm": rimon, "rilim_ohm": rilim, "rated_a": round(a, 2),
                       "iocp_a": [round(v, 1) for v in iocp], "fast_trip_min_a": round(fast, 1),
                       "cem_excursion_at_min_blanking_a": round(excursion_long, 1), "cem_peak_100us_a": round(spike, 1),
                       "soft_start_ms": round(t_ss * 1000, 1), "inrush_a_at_card_c": round(inrush, 2), "soa_w_sqrt_s": round(soa, 2),
                       "qod_to_vfb_s_at_card_c": round(t_qod, 1), "efuse_w_each": round(heat, 3), "efuse_tj_c": round(tj, 1)}
    r["lanes"] = lanes
    r["blanking_ms"] = [round(v * 1000, 1) for v in t_blank]
    r["viref_v"] = [round(v, 3) for v in viref]
    # EN when commanded off: inside every device's quick-output-discharge window.
    lo = V3V3[0] * product.R_EN_OFF * (1 - TOL_R) / (product.R_EN_UP * (1 + TOL_R) + product.R_EN_OFF * (1 - TOL_R))
    hi = V3V3[1] * product.R_EN_OFF * (1 + TOL_R) / (product.R_EN_UP * (1 - TOL_R) + product.R_EN_OFF * (1 + TOL_R))
    assert e.dim("en_off_max") < lo and hi < e.dim("uvlo_fall_secondary_min"), ("EN off level outside the discharge window", lo, hi)
    assert V3V3[0] > e.dim("uvlo_rise_max"), "EN on level below the eFuse's turn-on threshold"
    q = lib_part("aos-ao3400a")
    assert HOLD_V > q.dim("vgs_th_max") + 0.5, "pump hold too low to turn the OFF switch on"
    # Dead-man release: the hold capacitor discharges through the bleed resistor to the NMOS threshold.
    t_rel = (product.R_BLEED * product.C_HOLD * math.log(HOLD_V / q.dim("vgs_th_max")),
             product.R_BLEED * product.C_HOLD * math.log(HOLD_V / q.dim("vgs_th_min")))
    assert 0.02 < t_rel[0] and t_rel[1] < 0.5, ("dead-man release outside 20-500 ms", t_rel)
    # Latch clear: both NMOS on; EN is the divider's current through the two channels' resistance.
    q_r = q.dim("rds_on_2v5_max")
    en_clear = V3V3[1] * 2 * q_r / (product.R_EN_UP * (1 - TOL_R) + 2 * q_r)
    assert en_clear < e.dim("en_off_min"), ("latch clear leaves EN above VSD(F)", en_clear)
    # The hold-sense resistor can't turn the OFF switch on: a GPIO driven high through it against the bleed.
    v_sense = V3V3[1] * product.R_BLEED / (product.R_BLEED + product.R_SENSE)
    assert v_sense < q.dim("vgs_th_min"), ("the hold-sense resistor can hold a channel off", v_sense)
    r["hold_sense_max_v"] = round(v_sense, 3)
    r["en_off_v"] = [round(lo, 3), round(hi, 3)]
    r["en_clear_v"] = round(en_clear, 4)
    r["dead_man_release_ms"] = [round(v * 1000, 1) for v in t_rel]
    # ADC ranges: every input under VDDA at its worst.
    imon_max = e.dim("scalable_fast_trip_max") * viref[2]  # IMON reads VIREF at IOCP
    vout_max = lib_part("littelfuse-smdj12a").dim("vc_max") * product.R_VLO / (product.R_VLO + product.R_VHI)
    assert imon_max < V3V3[0] and vout_max < V3V3[0], ("ADC input over VDDA", imon_max, vout_max)
    r["adc_v"] = {"imon_at_iocp": round(viref[1], 3), "imon_at_fast_trip_max": round(imon_max, 2), "vout_at_12v6": round(V_IN_MAX / 11, 3),
                  "vout_at_tvs_clamp": round(vout_max, 2)}
    # Logic supply: the regulator's heat from the riser input.
    ldo = lib_part("microchip-mcp1792-3302h-db")
    mcu = lib_part("st-stm32f072rbt6")
    i_3v3 = mcu.dim("idd_run_48mhz_max") + 0.002 + 2 * 3.3 / (product.R_EN_UP + product.R_EN_OFF) + 6 * 3.3 / product.R_PULL
    p_ldo = (V_IN_MAX - 3.3) * i_3v3
    tj_ldo = AMBIENT_C + p_ldo * ldo.dim("theta_ja")
    assert i_3v3 < ldo.dim("iout_max") and V_IN_MAX < ldo.dim("vin_max") and tj_ldo < ldo.dim("tj_max") - 25, ("logic supply", i_3v3, tj_ldo)
    r["logic_supply"] = {"i_3v3_ma": round(i_3v3 * 1000, 1), "ldo_w": round(p_ldo, 3), "ldo_tj_c": round(tj_ldo, 1)}
    r["allowances"] = {"card_input_capacitance_f": CARD_INPUT_C, "ambient_c": AMBIENT_C, "v3v3_band": V3V3, "riser_3v3_a": RISER_3V3_A,
                       "pump_hold_v": HOLD_V}
    return r
