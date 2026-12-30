"""Texture packs for the Windows program: a folder, a .zip or a converted .hdpk, by the converter's own rules (hdpack/pack.cpp)."""
import io
import json
import os
import struct
import sys
import tempfile
import unittest
import zipfile

from mh4g_build import textures
from mh4g_build.errors import Refusal

A = "tex1_64x64_0123456789ABCDEF_13.png"
B = "tex1_128x32_FEDCBA9876543210_12.png"
OPTIONS = {"options": {"skip_mipmap": False, "flip_png_files": True, "use_new_hash": True}}


def tree(root, files):
    for name, data in files.items():
        p = os.path.join(root, *name.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data if isinstance(data, bytes) else json.dumps(data).encode())


def zipped(path, files, **kw):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data if isinstance(data, bytes) else json.dumps(data))


def hdpk(entries=3, size=None, version=1, magic=b"MH4HDPK1"):
    body = bytes(entries * 40)
    total = 64 + len(body)
    return struct.pack("<8sIIIIQQI", magic, version, 0, entries, 40, 64, size or total, 0).ljust(64, b"\0") + body


class ExamineBoth(unittest.TestCase):
    """The same pack, as a folder and as a .zip, is read the same way."""

    def both(self, files):
        with tempfile.TemporaryDirectory() as d:
            tree(os.path.join(d, "pack"), files)
            zipped(os.path.join(d, "pack.zip"), files)
            a = textures.examine(os.path.join(d, "pack"))
            b = textures.examine(os.path.join(d, "pack.zip"))
            self.assertEqual((a.textures, a.root, a.ignored, a.estimate), (b.textures, b.root, b.ignored, b.estimate))
            self.assertEqual((a.kind, b.kind), ("folder", "zip"))
            return a

    def refused(self, files, key):
        with tempfile.TemporaryDirectory() as d:
            tree(os.path.join(d, "pack"), files)
            zipped(os.path.join(d, "pack.zip"), files)
            for n in ("pack", "pack.zip"):
                with self.assertRaises(Refusal) as e:
                    textures.examine(os.path.join(d, n))
                self.assertEqual(e.exception.key, key)
            return e.exception

    def test_any_folders_inside_are_fine(self):
        p = self.both({A: b"1", "Mapas/Aldea/" + B: b"2", "leeme.txt": b"x"})
        self.assertEqual((p.textures, p.root, p.has_json), (2, "", False))
        self.assertEqual(p.ignored, {"other": 1})

    def test_names_that_do_not_count(self):
        p = self.both({A: b"", "aa" + B: b"", "my sword.png": b"", "tex1_8x8_AA_3.a.b.png": b"", "tex1_8x8_AB_3.PNG": b"",
                       "tex1_8x8_AC_3.dds": b"", "tex1_8x8_AD_3.ktx2": b""})
        self.assertEqual(p.textures, 1)
        self.assertEqual(p.ignored, {"name": 3, "capitals": 1, "dds": 1, "ktx": 1})

    def test_trailing_text_and_the_normal_map(self):
        p = self.both({"tex1_8x8_AA_3_mip0.png": b"", "tex1_8x8_AA_3.norm.png": b"", "tex1_8x8_0xAB_3.png": b""})
        self.assertEqual((p.textures, p.ignored), (2, {}))

    def test_a_repeated_texture_counts_once(self):
        self.assertEqual(self.both({"a/" + A: b"", "b/" + A: b""}).textures, 1)

    def test_pack_json_in_a_folder_inside_sets_the_root(self):
        p = self.both({"load/textures/0004000000126100/pack.json": OPTIONS, "load/textures/0004000000126100/x/" + A: b"",
                       "load/textures/0004000000126100/tex1_8x8_AA_3.dds": b"", "otros/" + B: b""})
        self.assertEqual((p.root, p.textures, p.has_json), ("load/textures/0004000000126100", 2, True))
        self.assertEqual(p.ignored, {"outside": 1})

    def test_pack_json_can_name_the_files(self):
        self.assertEqual(self.both({"pack.json": dict(OPTIONS, textures={"AB": "x/espada.png", "CD": ["espada.png"], "zz": "n.png"}),
                                    "x/espada.png": b""}).textures, 2)

    def test_two_packs_in_one_folder(self):
        e = self.refused({"uno/pack.json": OPTIONS, "uno/" + A: b"", "dos/pack.json": OPTIONS, "dos/" + B: b""}, "pack-several")
        self.assertIn("uno", e.es)
        self.assertIn("dos", e.es)

    def test_a_broken_pack_json(self):
        for bad in (b"{", b"[]", {"options": {"skip_mipmap": True}}, {"options": {"skip_mipmap": 1, "flip_png_files": True, "use_new_hash": True}}):
            self.refused({"pack.json": bad, A: b""}, "pack-json")

    def test_nothing_usable(self):
        self.refused({"espada.png": b"", "leeme.txt": b""}, "pack-names")
        self.refused({"leeme.txt": b""}, "pack-empty")

    def test_a_compressed_file_inside(self):
        e = self.refused({"paquete.7z": b"", "leeme.txt": b""}, "pack-inner")
        self.assertIn("paquete.7z", e.es)

    def test_left_out_folders(self):
        with tempfile.TemporaryDirectory() as d:
            tree(d, {"Xbox/" + A: b"", "ok/" + B: b""})
            p = textures.examine(d, ["xbox"])
            self.assertEqual((p.textures, p.ignored), (1, {"excluded": 1}))


class ExamineOne(unittest.TestCase):
    def file(self, name, data):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = os.path.join(d.name, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def refused(self, path, key):
        with self.assertRaises(Refusal) as e:
            textures.examine(path)
        self.assertEqual(e.exception.key, key)

    def test_a_converted_archive(self):
        p = textures.examine(self.file("mio.hdpk", hdpk(7)))
        self.assertEqual((p.kind, p.textures, p.name), ("hdpk", 7, "mio"))
        for bad in (hdpk(magic=b"XXXXXXXX"), hdpk(size=999), hdpk(entries=0), hdpk(version=2), b"MH4H"):
            self.refused(self.file("mio.hdpk", bad), "hdpk-bad")

    def test_rar_and_7z_say_to_unpack_first(self):
        for n in ("p.rar", "p.7z", "P.RAR"):
            self.refused(self.file(n, b"xx"), "pack-rar")

    def test_other_files(self):
        self.refused(self.file("p.png", b"xx"), "pack-kind")
        self.refused(self.file("p.zip", b"not a zip"), "pack-zip")
        self.refused("Z:/none/at/all", "pack-missing")

    def test_a_zip_with_a_password(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(A, b"1")
        data = bytearray(buf.getvalue())
        data[6] |= 1                                              # the local header's and the directory's "encrypted" bit
        data[data.index(b"PK\x01\x02") + 8] |= 1
        self.refused(self.file("p.zip", bytes(data)), "pack-password")

    def test_the_size_on_the_card_is_estimated_from_the_names(self):
        with tempfile.TemporaryDirectory() as d:
            tree(d, {"tex1_1024x1024_AA_3.png": b""})             # twice the game's size and its smaller copies, a byte per pixel, and a tenth
            self.assertAlmostEqual(textures.examine(d).estimate, 2048 * 2048 * 4 / 3 * 1.1, delta=2048)


class StageTest(unittest.TestCase):
    def test_a_zip_is_unpacked_with_only_what_the_converter_uses(self):
        with tempfile.TemporaryDirectory() as d:
            z = os.path.join(d, "p.zip")
            zipped(z, {"id/pack.json": OPTIONS, "id/a/" + A: b"first", "id/b/" + A: b"second", "id/b/" + B: b"b", "id/leeme.txt": b"x",
                       "fuera/" + B: b"no"})
            out = os.path.join(d, "out")
            textures.stage(textures.examine(z), out)
            got = sorted(os.path.relpath(os.path.join(r, f), out).replace(os.sep, "/") for r, _, fs in os.walk(out) for f in fs)
            self.assertEqual([os.path.basename(g) for g in got], [A, B, A, "pack.json"])
            first = [g for g in got if g.endswith(A)][0]
            self.assertEqual(open(os.path.join(out, first), "rb").read(), b"first")     # the first one still sorts first

    def test_names_that_climb_out_of_the_folder_stay_inside(self):
        with tempfile.TemporaryDirectory() as d:
            z = os.path.join(d, "p.zip")
            zipped(z, {"../../" + A: b"1", "C:/x/" + B: b"2"})
            out = os.path.join(d, "a", "b", "out")
            textures.stage(textures.examine(z), out)
            for r, _, fs in os.walk(d):
                for f in fs:
                    if f.startswith("tex1_"):
                        self.assertTrue(os.path.join(r, f).startswith(out))

    def test_a_folder_is_used_where_it_is(self):
        with tempfile.TemporaryDirectory() as d:
            tree(d, {"id/pack.json": OPTIONS, "id/" + A: b""})
            p = textures.examine(d)
            self.assertFalse(textures.needs_stage(p))
            self.assertEqual(textures.folder_of(p), os.path.join(d, "id"))

    def test_a_folder_with_files_the_converter_trips_on_is_staged(self):
        with tempfile.TemporaryDirectory() as d:
            tree(d, {A: b"1", A.replace(".png", ".ktx2"): b"2"})
            p = textures.examine(d)
            self.assertTrue(textures.needs_stage(p))
            out = os.path.join(d, "out")
            textures.stage(p, out)
            self.assertEqual([f for _, _, fs in os.walk(out) for f in fs], [A])


FAKE = """import sys
pack, out = sys.argv[1], sys.argv[sys.argv.index('-o') + 1]
if 'bad' in pack: sys.exit('mh4n_hdpack: no good')
for i in range(1, 4): print(f'hdpack: {i}/3 textures ({i*33.3:.1f}%), 1.0 MiB written, 0 failed, {i} s, about {3-i} s left', flush=True)
open(out, 'wb').write(b'archive ' + ' '.join(sys.argv[2:]).encode())
print('hdpack: verified 3 entries')
"""


class ConvertTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = d.name
        self.tool = os.path.join(self.d, "fake.py")
        open(self.tool, "w").write(FAKE)

    def test_the_settings_are_the_projects_and_every_line_is_logged(self):
        lines = []
        out = os.path.join(self.d, "x.hdpk")
        textures.convert([sys.executable, self.tool], os.path.join(self.d, "pack"), out, lines.append, exclude=["Xbox"])
        text = open(out, "rb").read().decode()
        self.assertIn("--scale half --max-size 2048 --verify --exclude-dir Xbox", text)
        self.assertTrue(any("2/3 textures" in l for l in lines))

    def test_a_converter_that_fails_is_a_refusal_with_its_own_words(self):
        with self.assertRaises(Refusal) as e:
            textures.convert([sys.executable, self.tool], os.path.join(self.d, "bad"), os.path.join(self.d, "x.hdpk"), lambda t: None)
        self.assertIn("no good", e.exception.en)


class InstallTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.sd = os.path.join(d.name, "sd")
        self.dir = os.path.join(self.sd, "switch", "mh4g", "native", "hdpack")
        self.src = os.path.join(d.name, "nuevo.hdpk")
        open(self.src, "wb").write(hdpk(2))

    def test_it_goes_where_the_game_looks(self):
        textures.install(self.src, self.sd, "nuevo", replace=False, log=lambda t: None)
        self.assertEqual(os.listdir(self.dir), ["nuevo.hdpk"])

    def test_another_pack_on_the_card_is_not_removed_without_permission(self):
        os.makedirs(self.dir)
        open(os.path.join(self.dir, "viejo.hdpk"), "wb").write(b"old")
        self.assertEqual(textures.installed(self.sd), ["viejo.hdpk"])
        with self.assertRaises(Refusal) as e:
            textures.install(self.src, self.sd, "nuevo", replace=False, log=lambda t: None)
        self.assertEqual(e.exception.key, "pack-there")
        self.assertEqual(os.listdir(self.dir), ["viejo.hdpk"])

    def test_with_permission_only_the_new_one_stays_and_other_files_are_left(self):
        os.makedirs(self.dir)
        open(os.path.join(self.dir, "viejo.hdpk"), "wb").write(b"old")
        open(os.path.join(self.dir, "notas.txt"), "wb").write(b"mine")
        textures.install(self.src, self.sd, "nuevo", replace=True, log=lambda t: None)
        self.assertEqual(sorted(os.listdir(self.dir)), ["notas.txt", "nuevo.hdpk"])

    def test_the_same_pack_again_needs_no_permission(self):
        textures.install(self.src, self.sd, "nuevo", replace=False, log=lambda t: None)
        textures.install(self.src, self.sd, "nuevo", replace=False, log=lambda t: None)
        self.assertEqual(os.listdir(self.dir), ["nuevo.hdpk"])


if __name__ == "__main__":
    unittest.main()
