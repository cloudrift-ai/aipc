"""Tilted GPU extraction hood (35-degree fan). Dimensions are a fit prototype, in mm.

One broad hood covers the rear GPU array and bolts directly to the steel shelf. The fan screws
thread into M4 heat-set inserts in the fan panel. The T-nut pocket helpers below serve the exhaust
fan flange (rack_gpu_exhaust.py); they use a conservative 2020 hammer-nut envelope, not measured
Sutemribor dimensions.
"""
import math
from functools import lru_cache
import cadquery as cq
import berserk_platform as bp
from rack_shelf_coordinates import BERSERK_DY
import atx_shelf_mounts as atx_mount

CX, WIDTH = bp.GPU_CENTER, 173.32
X0 = CX - WIDTH/2
# The fan axis rises ANGLE above horizontal, aimed at the GPU exhaust (it meets the GPU rear ends
# about Z117). The panel's lower fan-face edge FAN_EDGE is the design input: as low and far forward
# as the printed floor (see FLOOR_LEAN) and the GPU tails allow. Behind it, Kenshin's RAM top is
# measured at about Z77 (owner, 2026-12-04); the layout asserts the fan clears it.
ANGLE = 35.0
FAN_EDGE_Y, FAN_EDGE_Z = 384.5+BERSERK_DY, 70.0
# PANEL places the fan face (and everything bolted to it) 10 mm off the hood's panel datum.
# The panel itself is PANEL_T thick at the fan face; four bosses add depth only at the inserts.
HEIGHT, PANEL, WALL = 148.0, 10.0, 3.2
PANEL_T = 4.0
# Four nominal40mm GPU bodies follow H12D SLOT_PLANES minus36mm and Z24..135.15.
GPU_END_Y, FIT_GAP = bp.REAR_Y, 1.5
BASE_Y, BASE_END_Y, BASE_T = 333.0+BERSERK_DY, 363.0+BERSERK_DY, 6.0
BASE_TOE_Y = BASE_Y + BASE_T  # The mouth edge meets the shelf here.
# The mouth is one straight edge from the base toe up to the roof at MOUTH_ANGLE, as the owner
# sketched (2026-12-04): a short hood over the GPU tails, with a direct path to the fan. It
# passes the top-front corner of the owner's hand cut for Berserk's mini-jacks (about Y339 Z46),
# so the plugs sit in the open mouth and the sidewall needs no notch.
MOUTH_ANGLE, INLET_BOTTOM, INLET_TOP = 60.0, 0.0, 150.0
INLET_Y = BASE_TOE_Y - INLET_TOP/math.tan(math.radians(MOUTH_ANGLE))
from hwkit import spec
_FAN = spec.get('sanyo-denki-9gv1412p1g001')
FAN_SIZE, FAN_DEPTH, FAN_FLANGE, PITCH = _FAN.dim('size'), _FAN.dim('depth'), _FAN.dim('flange_thickness'), _FAN.dim('hole_pitch')
FAN_HOLE = _FAN.dim('hole_diameter')
_INSERT = spec.get('heat-set-insert-m4x8-1')
INSERT_HOLE, INSERT_D, INSERT_L = _INSERT.dim('hole_diameter'), _INSERT.dim('outer_diameter'), _INSERT.dim('length')
FAN_SCREW_L, FAN_WASHER_T = 12.0, 1.0  # M4x12 + OD9x1 washer: 7 mm into the 8.1 mm insert
# Insert boss: 4 mm of wall around the hole, 1 mm of melt room past the insert's end.
BOSS_D, BOSS_H = INSERT_HOLE + 2*4.0, INSERT_L + 1.0
assert PANEL_T <= BOSS_H <= PANEL, (PANEL_T, BOSS_H)
ANCHORS=((CX-55.0,347.0+BERSERK_DY),(CX+55.0,347.0+BERSERK_DY),(CX,352.5+BERSERK_DY))
SLOT_LENGTH, SLOT_WIDTH = 8.0,5.5
NUT_BODY=(11.5,5.7,4.2)
NUT_POCKET=(12.2,6.4,4.8)
NUT_SOURCE='https://www.amazon.ae/Sutemribor-Hammer-Fastener-Aluminum-Profile/dp/B07FPLZXTF'
NUT_REFERENCE='https://www.motedis.com/shop/products_files/Motedis_S6BHASNM4-Drawing.pdf'
JOINT_X=()  # Integral fan panel: no plenum-to-base joint.
# Fan axis A=(0,CA,SA) points rear-up at ANGLE above horizontal; the panel's up direction is
# U=(0,-SA,CA). Local fan frame: X across, +Y down the panel (-U), +Z along A.
SA,CA=math.sin(math.radians(ANGLE)),math.cos(math.radians(ANGLE))
# Panel datum centre (t=0); the fan face is at t=PANEL.
CY, CZ = FAN_EDGE_Y-HEIGHT/2*SA-PANEL*CA, FAN_EDGE_Z+HEIGHT/2*CA-PANEL*SA
# Printed fan face down, every face must be within 45 degrees of the fan axis: the floor wall
# (base end to FAN_EDGE) must lean rearward at least 45-ANGLE degrees going up.
FLOOR_LEAN = max(0.0, 45.0-ANGLE)
BASE_ARCH = 2.0  # base-to-floor inside arch radius (owner, 2026-12-04)


def place(shape):
    # Local XY is the fan face, Z is airflow; upper local Y points front/up.
    return shape.rotate((0,0,0),(1,0,0),ANGLE-90).translate((CX,CY,CZ))


def point(x,v,t=0):
    # v along U (panel up), t along A (fan axis).
    return [CX+x,CY-SA*v+CA*t,CZ+CA*v+SA*t]


def normalize(shape):
    b=shape.val().BoundingBox();return shape.translate((-b.xmin,-b.ymin,-b.zmin))


def face_down(shape):
    # Fan-facing surface down, turned90deg to center the long side on bed X.
    s=shape.translate((-CX,-CY,-CZ)).rotate((0,0,0),(1,0,0),90-ANGLE)
    return normalize(s.rotate((0,0,0),(1,0,0),180).rotate((0,0,0),(0,0,1),90))


def fan_envelope():
    return place(cq.Workplane('XY').rect(140,140).extrude(FAN_DEPTH).translate((0,0,PANEL)))


def fan():
    opening=cq.Workplane('XY').rect(138,138).extrude(4).intersect(cq.Workplane('XY').circle(73.5).extrude(4))
    f=cq.Workplane('XY').rect(140,140).extrude(4).cut(opening)
    for x in (-PITCH/2,PITCH/2):
        for y in (-PITCH/2,PITCH/2):f=f.cut(cq.Workplane('XY').center(x,y).circle(FAN_HOLE/2).extrude(4))
    barrel=cq.Workplane('XY').circle(70).circle(67).extrude(FAN_DEPTH)
    return place(f.union(f.translate((0,0,FAN_DEPTH-4))).union(barrel).translate((0,0,PANEL)))


def pocket_cut(x,y,from_t=0):
    return cq.Workplane('XY',origin=(x,y,from_t)).rect(*NUT_POCKET[:2]).extrude(NUT_POCKET[2])


def nut(x,y,t=0.6):
    return (cq.Workplane('XY',origin=(x,y,t)).rect(*NUT_BODY[:2]).extrude(NUT_BODY[2])
            .cut(cq.Workplane('XY',origin=(x,y,t)).circle(2).extrude(NUT_BODY[2])))


def prism(points,x,width):
    return cq.Workplane('YZ',origin=(x,0,0)).polyline(points).close().extrude(width)


@lru_cache(None)
def parts():
    # A single five-sided outline governs all exterior walls. The fan panel
    # reaches this outline, removing the former roof lips and panel-end steps.
    _,yb,zb=point(0,-HEIGHT/2,PANEL)
    assert abs(yb-FAN_EDGE_Y)<1e-6 and abs(zb-FAN_EDGE_Z)<1e-6,(yb,zb)
    assert yb-BASE_END_Y >= zb*math.tan(math.radians(FLOOR_LEAN))-1e-6,('floor overhangs in print',yb,zb)
    _,yt,zt=point(0,HEIGHT/2,PANEL)
    outer=[(INLET_Y,INLET_TOP),(BASE_TOE_Y,0),
           (BASE_END_Y,0),(yb,zb),(yt,zt)]
    envelope=prism(outer,X0,WIDTH)
    shell=prism(outer,X0,WALL).union(prism(outer,X0+WIDTH-WALL,WALL))
    roof_drop=WALL*math.sqrt(1+((zt-INLET_TOP)/(yt-INLET_Y))**2)
    roof=[(INLET_Y,INLET_TOP),(yt,zt),(yt,zt-roof_drop),
          (INLET_Y,INLET_TOP-roof_drop)]
    floor_shift=WALL*math.sqrt(1+((yb-BASE_END_Y)/zb)**2)
    floor=[(BASE_END_Y,0),(yb,zb),(yb-floor_shift,zb),
           (BASE_END_Y-floor_shift,0)]
    shell=shell.union(prism(roof,X0,WIDTH)).union(prism(floor,X0,WIDTH))
    # The base's front is the 60-degree mouth face (the envelope trims it).
    base=prism([(BASE_Y,BASE_T),(BASE_Y,0),(BASE_END_Y,0),(BASE_END_Y,BASE_T)],X0,WIDTH)
    shell=shell.union(base)
    # A BASE_ARCH concave arch blends the base top into the floor wall, so the base's downward
    # face (in print) starts gradually. The centre shelf washer limits it (owner chose 2 mm).
    py=BASE_END_Y-floor_shift+BASE_T*(yb-BASE_END_Y)/zb
    d1=(-1.0,0.0);L=math.hypot(yb-BASE_END_Y,zb);d2=((yb-BASE_END_Y)/L,zb/L)
    half=math.acos(d1[0]*d2[0]+d1[1]*d2[1])/2
    tl=BASE_ARCH/math.tan(half);bis=(d1[0]+d2[0],d1[1]+d2[1]);bl=math.hypot(*bis)
    cy,cz=py+bis[0]/bl*BASE_ARCH/math.sin(half),BASE_T+bis[1]/bl*BASE_ARCH/math.sin(half)
    my,mz=cy+(py-cy)/math.hypot(py-cy,BASE_T-cz)*BASE_ARCH,cz+(BASE_T-cz)/math.hypot(py-cy,BASE_T-cz)*BASE_ARCH
    arch=(cq.Workplane('YZ',origin=(X0,0,0)).moveTo(py,BASE_T).lineTo(py+d1[0]*tl,BASE_T)
          .threePointArc((my,mz),(py+d2[0]*tl,BASE_T+d2[1]*tl)).close().extrude(WIDTH))
    shell=shell.union(arch)
    # No internal ribs (they print through the 3.2 mm walls as lines). The sidewalls join the base
    # to the floor; the fan's weight sits over the base strip. The fan panel is PANEL_T thick,
    # flush with the fan face; the M4 x 8.1 inserts get round bosses on the chamber side instead
    # of a 10 mm plate, each joined to its nearest wall (roof or floor) by a boss-wide web so no
    # thin crevice is left between boss and wall.
    panel=cq.Workplane('XY').rect(WIDTH,HEIGHT).extrude(PANEL_T).translate((0,0,PANEL-PANEL_T))
    for x in (-PITCH/2,PITCH/2):
        for y in (-PITCH/2,PITCH/2):
            # The web runs past the panel edge through the wall; the envelope trims it flush with
            # the outside, so it merges into the wall with no step where the two meet.
            edge=math.copysign(HEIGHT/2+4*WALL,y)
            boss=(cq.Workplane('XY').center(x,y).circle(BOSS_D/2).extrude(BOSS_H)
                  .union(cq.Workplane('XY').center(x,(y+edge)/2).rect(BOSS_D,abs(edge-y)).extrude(BOSS_H)))
            panel=panel.union(boss.translate((0,0,PANEL-BOSS_H)))
    shell=shell.union(place(panel)).intersect(envelope)
    opening=(cq.Workplane('XY').rect(138,138).extrude(PANEL+2*WALL)
             .intersect(cq.Workplane('XY').circle(73.5).extrude(PANEL+2*WALL))
             .translate((0,0,-2*WALL)))
    shell=shell.cut(place(opening))
    for x in (-PITCH/2,PITCH/2):
        for y in (-PITCH/2,PITCH/2):
            # Heat-set insert hole straight through the panel; the insert is pressed in
            # flush from the fan face (bed face in print), the rest of the hole takes the melt.
            shell=shell.cut(place(cq.Workplane('XY').center(x,y).circle(INSERT_HOLE/2).extrude(PANEL)))
    for x,y in ANCHORS:
        shell=shell.cut(cq.Workplane('XY').center(x,y).slot2D(SLOT_LENGTH,SLOT_WIDTH,90).extrude(BASE_T))
    # Berserk's mini-jack plugs sit in the open mouth (owner's fit of the first print). The rest of
    # the generic ATX reserve above the mouth stays covered, so only Kenshin's reserve is asserted.
    for name in ('Kenshin',):
        r=atx_mount.io_keepout(name);(a0,a1),(b0,b1),(c0,c1)=r['x_range_mm'],r['y_range_mm'],r['z_range_mm']
        hit=shell.intersect(cq.Workplane('XY').box(a1-a0,b1-b0,c1-c0,centered=False).translate((a0,b0,c0)))
        assert not hit.solids().vals() or hit.val().Volume()<1e-3,(name,'hood enters rear I/O reserve')
    shell=shell.clean()
    post_slots=[]  # All eight rods remain inside the broad open mouth.
    # T-nut pocket (exhaust fan flange) and one heat-set insert hole (hood fan panel)
    # 10 mm deep (deeper than the hood's 9.1 mm insert bosses), to test both in HT-PLA-GF before plate 12.
    coupon=cq.Workplane('XY').box(24,36,PANEL,centered=(False,False,False))
    coupon=coupon.cut(pocket_cut(12,11,5.2)).cut(cq.Workplane('XY').center(12,11).circle(2.25).extrude(PANEL))
    coupon=coupon.cut(cq.Workplane('XY').center(12,27).circle(INSERT_HOLE/2).extrude(PANEL))
    for name,shape in [('shroud',shell),('coupon',coupon)]:
        assert shape.val().isValid() and len(shape.solids().vals())==1,(name,len(shape.solids().vals()))
    return shell,coupon,post_slots


def hardware():
    out={};records=[]
    for x in (-PITCH/2,PITCH/2):
        for v in (-PITCH/2,PITCH/2):
            # M4x12 from the open fan corner into a heat-set insert flush with the fan face.
            seat=PANEL+FAN_FLANGE+FAN_WASHER_T
            shaft=cq.Workplane('XY',origin=(x,v,seat-FAN_SCREW_L)).circle(2).extrude(FAN_SCREW_L)
            head=cq.Workplane('XY',origin=(x,v,seat)).circle(4).extrude(4)
            washer=cq.Workplane('XY',origin=(x,v,seat-FAN_WASHER_T)).circle(4.5).circle(2.25).extrude(FAN_WASHER_T)
            insert=(cq.Workplane('XY',origin=(x,v,PANEL-INSERT_L)).circle(INSERT_D/2).extrude(INSERT_L)
                    .cut(cq.Workplane('XY',origin=(x,v,PANEL-INSERT_L)).circle(2).extrude(INSERT_L)))
            engagement=PANEL-(seat-FAN_SCREW_L)
            assert 0<engagement<=INSERT_L,(engagement,INSERT_L)
            out[f'inlet_M4_{x}_{v}']=place(shaft.union(head).union(washer).union(insert))
            # A long 3 mm hex bit passes through the corresponding outlet hole.
            out[f'inlet_driver_{x}_{v}']=place(cq.Workplane('XY',origin=(x,v,seat+4)).circle(1.5).extrude(40))
            records.append({'center_mm':point(x,v,PANEL),'axis':[0,CA,SA], 'fastener':'M4x12 socket-cap screw, OD9x1 washer, M4x8.1 heat-set insert','insert_hole_mm':INSERT_HOLE,'insert_length_mm':INSERT_L,'thread_engagement_mm':round(engagement,2),'insert_dimensions_evidence':'listing'})
    return out,records


def print_parts():
    shell,coupon,_=parts()
    return {'v100_gpu_shroud':face_down(shell),'v100_screw_fit_sample':coupon}


def report():
    b=fan_envelope().val().BoundingBox()
    return {'status':'one broad rear-array hood with three internal shelf anchors; fit prototype',
      'fan_selected':_FAN.name,'fan_body_mm':[140,140,38],
      'fan_hole_pitch_mm':PITCH,'fan_hole_diameter_mm':4.5,
      'fan_dimension_source':'https://publish.sanyodenki.com/San_Ace_E/book/data/San_Ace_E.pdf pp185-188',
      'angle_up_from_horizontal_deg':ANGLE,'panel_center_xyz_mm':[CX,CY,CZ],
      'fan_top_z_mm':round(b.zmax,2),'rack_space':'fan reaches above 222.25mm component planning band; keep existing duct space to inner ceilingZ400 clear',
      'GPU_inlet_y_mm':INLET_Y,'outer_width_mm':WIDTH,
      'rear_GPU_coverage_mm':GPU_END_Y-INLET_Y,'side_body_clearance_mm':2.5,
      'base_y_range_mm':[BASE_Y,BASE_END_Y],'base_thickness_mm':BASE_T,
      'base_ground_y_range_mm':[BASE_TOE_Y,BASE_END_Y],'base_front':'60-degree mouth face',
      'adapter_rail_gap_mm':BASE_TOE_Y-BASE_T/math.tan(math.radians(MOUTH_ANGLE))-(bp.REAR_Y+16.5),'individual_rod_cutouts':0,
      'support':'continuous sidewalls into6mm base; three M4 shelf bolts carry fan and hood; flex duct separately supported',
      'inlet_edge_yz_mm':[[INLET_Y,INLET_TOP],[BASE_TOE_Y,0]],'mouth_angle_deg':MOUTH_ANGLE,
      'shelf_slot_size_mm':[SLOT_LENGTH,SLOT_WIDTH],'shelf_slot_checked_travel_mm':[-1.25,1.25],
      'shelf_hardware':'3 M4x16 bolts,3 nuts,6 OD12x1 steel washers; verify actual stack',
      'rear_IO_fit':'Berserk mini-jacks sit in the open mouth: the mouth edge passes the top-front corner of the owner hand cut on the first print (2026-12-04); no sidewall notch; Kenshin reserve asserted clear',
      'fan_panel_mm':PANEL_T,'fan_insert_boss_mm':{'diameter':BOSS_D,'depth_from_fan_face':BOSS_H},'plenum_wall_mm':WALL,'shelf_anchors_xy_mm':ANCHORS,
      'material':'Polymaker HT-PLA-GF; 0.4mm hardened steel nozzle;230C nozzle/50C bed',
      'fan_insert':f'M4 x {INSERT_L:g} heat-set insert in a {INSERT_HOLE:g} mm through hole, pressed in flush from the fan face; not annealed; test the hole on the plate 11 coupon first',
      'fan_flange_mm':FAN_FLANGE,'fan_screw':f'M4x{FAN_SCREW_L:g} socket-cap, {FAN_SCREW_L-FAN_WASHER_T-FAN_FLANGE:g} mm into the insert',
      'exhaust_flange_nut':{'type':'M4 2020 hammer T-nut; rectangular back-loaded pocket in the exhaust fan flange (pocket faces away from the fan)',
                            'body_reference_mm':NUT_BODY,'pocket_mm':NUT_POCKET,'reference_drawing':NUT_REFERENCE,'selected_link':NUT_SOURCE,
                            'fit':'selected Sutemribor dimensions unverified; print the plate 11 coupon first; 12.2x6.4x4.8 pocket is provisional'},
      'inlet_hardware':f'4 M4x{FAN_SCREW_L:g} socket-cap screws, 4 M4x{INSERT_L:g} heat-set inserts, 4 OD9x1 washers; clamp only inlet flange',
      'joint_hardware':'none; fan panel is integral with shroud',
      'assembly_order':'print and test the plate 11 coupon; press the four fan inserts in flush from the fan face; tighten Kenshin front motherboard anchors first; lower bare hood over rear array; fix three internal M4 shelf bolts through open fan aperture using long driver, before fan/duct; seal common inlet/underside with secured nonconductive flexible gasket; install fan then separately supported duct',
      'print_orientation':'integral fan face down, rotated90deg in XY; no internal ribs; no removable supports (plate 12)',
      'seal':'broad secured flexible nonconductive foam/tape skirt across common lower opening and front/side perimeter; keep GPU vents open and exclude PCB contacts; seal all bypasses before thermal testing',
      'airflow':'four V100 heatsinks to common plenum, pull fan, flexible duct and inner-ceiling chamber; actual pressure/flow and temperatures require load testing',
      'fan_rated_current_A':_FAN.dim('current'),'fan_rated_power_W':_FAN.dim('power'),'fan_free_air_CFM':_FAN.dim('airflow'),'fan_shutoff_pressure_Pa':_FAN.dim('static_pressure'),'fan_full_speed_noise_dBA':_FAN.dim('noise'),
      'ratings_limit':'free-air and shutoff endpoints are not operating airflow; no thermal qualification yet',
      'thermal_verified':False,'physical_fit_verified':False,
      'anneal':'not annealed (owner, 2026-12-02): HDT 59.7C as printed; 50C on the hood is the inspection trigger'}
