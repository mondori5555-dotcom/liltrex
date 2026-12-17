// Folded wing cradle. All dimensions in mm. A static tabletop prototype.
phone_width = 77;
case_depth = 12;
gap_extra = 2;
$fn=32;
wing_w=15;
wing_spacing=phone_width*0.64;
width=max(wing_spacing+wing_w+8,phone_width+10);
seat=case_depth+gap_extra;
base_depth=max(67,seat+52);
base_h=4;
assert(phone_width>=55 && phone_width<=110, "Use portrait phone widths 55–110 mm");
assert(case_depth>=7 && case_depth<=24, "Use case depths 7–24 mm");

module base() {
  translate([0,base_depth/2,0])
    linear_extrude(height=base_h)
      offset(r=3) square([width-6,base_depth-6],center=true);
}
module y_z_profile(points,x,ww) {
  translate([x-ww/2,0,0]) rotate([90,0,90])
    linear_extrude(height=ww,convexity=3) polygon(points);
}
module wings() {
  for(x=[-wing_spacing/2,wing_spacing/2]){
    // Folded rear buttress: slopes backwards against phone and slopes down to the base at the rear.
    y_z_profile([[12+seat,base_h-0.25],[31+seat,57],[34+seat,57],
                 [base_depth-4,base_h-0.25]],x,wing_w);
    // Two lowered front lips leave the middle open.
    y_z_profile([[5,base_h-0.25],[9,base_h+7],[12,base_h+7],
                 [12,base_h-0.25]],x,wing_w);
  }
}
union(){base();wings();}
