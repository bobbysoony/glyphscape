# Run with: python -m unittest discover tools
import unittest

from PIL import Image

from convert import RAMP, convert


class ConvertTest(unittest.TestCase):
    def test_black_and_white_map_to_ramp_ends(self):
        img = Image.new("RGB", (40, 20), "black")
        img.paste((255, 255, 255), (20, 0, 40, 20))
        art = convert([img], [100], cols=8, colours=4)
        self.assertEqual(len(art["chars"]), 2)           # 20/40 * 8 cols / 2 (cell aspect)
        self.assertEqual(art["chars"][0][:4], "    ")      # black -> space
        self.assertEqual(art["chars"][0][4:], RAMP[-1] * 4)
        self.assertEqual(len(art["fg"][0]), 8)

    def test_gif_frames_share_one_palette(self):
        red, blue = Image.new("RGB", (16, 8), (255, 40, 40)), Image.new("RGB", (16, 8), (40, 40, 255))
        for f in (red, blue):
            f.paste((0, 0, 0), (0, 0, 4, 8))   # a black column, so brightness stretching has a dark end
        art = convert([red, blue], [70, 120], cols=4, colours=4)
        self.assertEqual([f["ms"] for f in art["frames"]], [70, 120])
        keys = {k for f in art["frames"] for row in f["fg"] for k in row} - {" "}
        self.assertTrue(keys <= set(art["palette"]))
        self.assertEqual(len(keys), 2)   # red and blue, nothing else


if __name__ == "__main__":
    unittest.main()
