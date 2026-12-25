import klayout.db as db, sys, json
ly=db.Layout(); ly.read(sys.argv[1]); top=ly.top_cells()[0]
memo={top.cell_index():1}
for ci in ly.each_cell_top_down():
    n=memo.get(ci,0)
    for i in ly.cell(ci).each_inst(): memo[i.cell_index]=memo.get(i.cell_index,0)+n*i.size()
P='sky130_sram_4kbyte_1rw1r_32x1024_8'
r=json.load(open(sys.argv[2]))
c={}
for v in r['violations']: c[v['cell']]=c.get(v['cell'],0)+1
tot=0
for k,n in c.items():
    m=memo[ly.cell(k).cell_index()]; tot+=n*m; print(k, "markers",n,"instances",m,"flat",n*m)
print("flat total",tot)
for n in ("sky130_fd_bd_sram__openram_dp_cell","sky130_fd_bd_sram__openram_dp_cell_replica","sky130_fd_bd_sram__openram_dp_cell_dummy"):
    print(n, memo[ly.cell(n).cell_index()])
ce=db.Region(top.begin_shapes_rec(ly.layer(81,2))).merged()
print("areaid_ce", [str(p.bbox()) for p in ce.each()])
