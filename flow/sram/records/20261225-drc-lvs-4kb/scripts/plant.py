"""Plant two 0.40 um met1 squares 0.10 um apart (m1.2 = 0.14 um) in the top cell,
in a window with no met1 within 2 um. Scratch copy only."""
import klayout.db as db, sys
src, dst = sys.argv[1], sys.argv[2]
ly = db.Layout(); ly.read(src)
top = ly.top_cells()[0]; m1 = ly.layer(68, 20)
reg = db.Region(top.begin_shapes_rec(m1)); reg.merge()
W, H = 900, 400
box = top.bbox()
for y in range(box.bottom + 3000, box.top - 3000, 1000):
    for x in range(box.left + 3000, box.right - 3000, 1000):
        win = db.Box(x - 2000, y - 2000, x + W + 2000, y + H + 2000)
        if (reg & db.Region(win)).is_empty():
            top.shapes(m1).insert(db.Box(x, y, x + 400, y + H))
            top.shapes(m1).insert(db.Box(x + 500, y, x + 900, y + H))
            ly.write(dst)
            print("gap_dbu", (x + 400, y, x + 500, y + H))
            sys.exit(0)
sys.exit("no free window")
