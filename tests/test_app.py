import sys, unittest
sys.path.insert(0, ".")
import app

class TestSignBridge(unittest.TestCase):
    def test_demo_translate(self):
        d = app.translate_sign({"text": "Where is the pharmacy?"})
        self.assertEqual(d["mode"], "demo")
        self.assertEqual(d["result"]["text"], "Where is the pharmacy?")
        self.assertEqual(d["model"], "iris.5.glance")
    def test_generate_requires_text(self):
        with self.assertRaises(ValueError):
            app.generate_sign({"text": "  "})
    def test_generate_demo(self):
        d = app.generate_sign({"text": "Please wait here"})
        self.assertEqual(d["endpoint"], "POST /sign/generations")
    def test_speech_demo(self):
        d = app.speech({"text": "Counter three"})
        self.assertEqual(d["endpoint"], "POST /audio/speech")

if __name__ == "__main__":
    unittest.main()
