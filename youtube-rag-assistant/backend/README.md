# Transcript service (optional)

Lets the demo page fetch a video's captions from a YouTube URL. Without it, paste the transcript into the page instead.

```bash
cd backend
pip install -r requirements.txt
python test_service.py                          # offline tests
uvicorn app:app --port 8001                     # start the service
```

Then open the demo page, paste a YouTube URL, and click **Fetch transcript**.

Limits: the video must have captions. YouTube can block requests from some cloud hosts, so run this on your own machine. The page itself makes no language-model calls.
