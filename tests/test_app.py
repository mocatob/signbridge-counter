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
    def test_queue_ticket_sequential_per_service(self):
        app._queue_counts.update({k: 0 for k in app._queue_counts}); app._queue_serving.update({k: 0 for k in app._queue_serving})
        a = app.queue_ticket({"service": "pharmacy"})
        b = app.queue_ticket({"service": "pharmacy"})
        c = app.queue_ticket({})
        self.assertEqual((a["ticket"], b["ticket"], c["ticket"]), ("P-001", "P-002", "S-001"))
        self.assertEqual(b["waiting_ahead"], 1)
    def test_queue_ticket_unknown_service(self):
        with self.assertRaises(ValueError):
            app.queue_ticket({"service": "vip"})
    def test_speech_demo(self):
        d = app.speech({"text": "Counter three"})
        self.assertEqual(d["endpoint"], "POST /audio/speech")

    def test_queue_next_calls_in_order_and_refuses_empty(self):
        app._queue_counts.update({k: 0 for k in app._queue_counts}); app._queue_serving.update({k: 0 for k in app._queue_serving})
        with self.assertRaises(ValueError):
            app.queue_next({"service": "pharmacy"})
        app.queue_ticket({"service": "pharmacy"}); app.queue_ticket({"service": "pharmacy"})
        n1 = app.queue_next({"service": "pharmacy"})
        self.assertEqual((n1["now_serving"], n1["still_waiting"]), ("P-001", 1))
        t3 = app.queue_ticket({"service": "pharmacy"})
        self.assertEqual((t3["ticket"], t3["waiting_ahead"], t3["now_serving"]), ("P-003", 1, "P-001"))
        app.queue_next({"service": "pharmacy"}); app.queue_next({"service": "pharmacy"})
        with self.assertRaises(ValueError):
            app.queue_next({"service": "pharmacy"})

    def test_queue_status_read_only(self):
        app._queue_counts.update({k: 0 for k in app._queue_counts}); app._queue_serving.update({k: 0 for k in app._queue_serving})
        s0 = app.queue_status({"service": "documents"})
        self.assertEqual((s0["issued"], s0["now_serving"], s0["waiting"], s0["next_ticket"]), (0, None, 0, "D-001"))
        app.queue_ticket({"service": "documents"}); app.queue_ticket({"service": "documents"}); app.queue_next({"service": "documents"})
        s1 = app.queue_status({"service": "documents"})
        self.assertEqual((s1["issued"], s1["now_serving"], s1["waiting"]), (2, "D-001", 1))
        self.assertEqual(app.queue_status({"service": "documents"}), s1)  # read-only, no state change
        with self.assertRaises(ValueError):
            app.queue_status({"service": "vip"})

if __name__ == "__main__":
    unittest.main()

class TestLivePayloadShapes(unittest.TestCase):
    def test_translate_url_input_shape(self):
        seen = {}
        orig_key, orig_call = app.API_KEY, app.api_call
        app.API_KEY = "test-only-not-real"
        app.api_call = lambda path, payload=None, method="POST": seen.update(path=path, payload=payload) or {"status": "completed", "text": "hello"}
        try:
            d = app.translate_sign({"video_url": "https://example.com/clip.mp4"})
        finally:
            app.API_KEY, app.api_call = orig_key, orig_call
        self.assertEqual(seen["payload"]["input"], {"url": "https://example.com/clip.mp4"})
        self.assertEqual(d["mode"], "live")
    def test_speech_input_shape(self):
        seen = {}
        orig_key, orig_call = app.API_KEY, app.api_call
        app.API_KEY = "test-only-not-real"
        app.api_call = lambda path, payload=None, method="POST": seen.update(payload=payload) or {"ok": True}
        try: app.speech({"text": "Counter three"})
        finally: app.API_KEY, app.api_call = orig_key, orig_call
        self.assertEqual(seen["payload"], {"input": "Counter three", "model": "tts.1"})

    def test_generate_input_shape(self):
        seen = {}
        orig_key, orig_call = app.API_KEY, app.api_call
        app.API_KEY = "test-only-not-real"
        app.api_call = lambda path, payload=None, method="POST": seen.update(path=path, payload=payload) or {"status": "completed"}
        try: app.generate_sign({"text": "Hello, thank you"})
        finally: app.API_KEY, app.api_call = orig_key, orig_call
        self.assertEqual(seen["path"], "/sign/generations")
        self.assertEqual(seen["payload"], {"input": {"text": "Hello, thank you"}, "model": "slg.3.xs"})
