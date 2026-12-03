# SPDX-License-Identifier: GPL-3.0-only

import io
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from agent import (
    build_gap_calibration_command,
    build_tspl_bitmap_job,
    get_tspl_printer_resolution,
    print_tspl_label,
    resolve_printer_name,
)


class TsplJobTests(unittest.TestCase):
    def png(self, color):
        image = Image.new("RGB", (8, 1), color)
        output = io.BytesIO()
        image.save(output, format="PNG")
        return output.getvalue()

    def test_gap_job_encodes_bitmap_and_page_copies(self):
        job = build_tspl_bitmap_job(
            self.png("black"), 3, 10, 10, 20.32, 20.32, "tspl_gap", 2.0
        )

        header, payload = job.split(b"BITMAP 0,0,1,8,0,", 1)
        self.assertIn(b"SIZE 10 mm,10 mm\r\n", header)
        self.assertIn(b"GAP 2.00 mm,0 mm\r\n", header)
        self.assertTrue(payload.endswith(b"\r\nPRINT 1,3\r\n"))
        self.assertEqual(payload[:8], b"\x00" * 8)

    def test_continuous_job_disables_gap_feed(self):
        job = build_tspl_bitmap_job(
            self.png("white"), 1, 10, 10, 20.32, 20.32, "tspl_continuous", 0
        )

        self.assertIn(b"GAP 0 mm,0 mm\r\n", job)
        bitmap = job.split(b"BITMAP 0,0,1,8,0,", 1)[1].split(b"\r\nPRINT", 1)[0]
        self.assertEqual(bitmap[:8], b"\xff" * 8)

    def test_job_supports_measured_label_height_and_gap(self):
        job = build_tspl_bitmap_job(
            self.png("black"), 1, 50, 25, 203, 203, "tspl_gap", 4.0
        )

        self.assertIn(b"SIZE 50 mm,25 mm\r\n", job)
        self.assertIn(b"GAP 4.00 mm,0 mm\r\n", job)
        self.assertIn(b"BITMAP 0,0,50,200,0,", job)

    def test_transparent_pixels_use_white_background(self):
        image = Image.new("RGBA", (8, 1), (0, 0, 0, 0))
        output = io.BytesIO()
        image.save(output, format="PNG")

        job = build_tspl_bitmap_job(
            output.getvalue(), 1, 10, 10, 20.32, 20.32, "tspl_gap", 2.0
        )
        bitmap = job.split(b"BITMAP 0,0,1,8,0,", 1)[1].split(b"\r\nPRINT", 1)[0]
        self.assertEqual(bitmap[:8], b"\xff" * 8)

    def test_calibration_uses_gap_mode_and_auto_detection(self):
        self.assertEqual(
            build_gap_calibration_command(2.0),
            b"GAP 2.00 mm,0 mm\r\nGAPDETECT\r\n",
        )
        self.assertEqual(
            build_gap_calibration_command(4.0),
            b"GAP 4.00 mm,0 mm\r\nGAPDETECT\r\n",
        )

    def test_old_e41_printer_name_resolves_to_current_windows_name(self):
        self.assertEqual(
            resolve_printer_name("E41 Pro", ["AiYinE41Pro", "Microsoft Print to PDF"]),
            "AiYinE41Pro",
        )

    @patch("agent.send_raw_to_printer")
    @patch("agent.win32print.ClosePrinter")
    @patch("agent.win32print.GetPrinter", return_value={"pDriverName": "AiYin E41 Pro"})
    @patch("agent.win32print.OpenPrinter", return_value=object())
    @patch("agent.win32ui.CreateDC")
    def test_tspl_e41_uses_native_dpi_if_graphic_printer_context_fails(
        self, create_dc, _open_printer, _get_printer, _close_printer, send_raw
    ):
        printer_dc = Mock()
        printer_dc.CreatePrinterDC.side_effect = RuntimeError("Unable to open printer")
        create_dc.return_value = printer_dc

        print_tspl_label(
            "AiYinE41Pro",
            self.png("black"),
            1,
            50,
            25,
            "tspl_gap",
            3,
        )

        payload = send_raw.call_args.args[1]
        self.assertIn(b"BITMAP 0,0,50,200,0,", payload)
        printer_dc.DeleteDC.assert_called_once_with()

    def test_invalid_gap_is_rejected(self):
        with self.assertRaises(ValueError):
            build_tspl_bitmap_job(
                self.png("black"), 1, 10, 10, 20.32, 20.32, "tspl_gap", 0
            )


if __name__ == "__main__":
    unittest.main()
