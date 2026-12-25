"""Per-layer flat XOR of two GDS streams plus a text-label comparison."""
import klayout.db as db, sys, json, collections
a, b = db.Layout(), db.Layout(); a.read(sys.argv[1]); b.read(sys.argv[2])
assert a.dbu == b.dbu
ta, tb = a.top_cells()[0], b.top_cells()[0]
def layers(ly): return {(ly.get_info(i).layer, ly.get_info(i).datatype) for i in ly.layer_indexes()}
def texts(ly, top, l):
    c = collections.Counter()
    it = top.begin_shapes_rec(ly.layer(*l))
    it.shape_flags = db.Shapes.STexts
    while not it.at_end():
        t = it.shape().text.transformed(it.trans())
        c[(t.string, t.x, t.y)] += 1
        it.next()
    return c
out = {"top": [ta.name, tb.name], "layers": {}}
for l in sorted(layers(a) | layers(b)):
    ra = db.Region(ta.begin_shapes_rec(a.layer(*l))); rb = db.Region(tb.begin_shapes_rec(b.layer(*l)))
    x = ra ^ rb
    xa, xb = texts(a, ta, l), texts(b, tb, l)
    out["layers"]["%d/%d" % l] = {"xor_polygons": x.count(), "xor_area_um2": x.area() * a.dbu ** 2,
        "bbox": str(x.bbox()) if x.count() else None, "labels": sum(xa.values()),
        "labels_differ": sum(((xa - xb) + (xb - xa)).values())}
out["geometry_identical"] = all(v["xor_polygons"] == 0 for v in out["layers"].values())
out["labels_identical"] = all(v["labels_differ"] == 0 for v in out["layers"].values())
json.dump(out, sys.stdout, indent=1)
