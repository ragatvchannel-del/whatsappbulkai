# One worker on purpose: the scheduler and sending threads live inside the app process.
# Threads give concurrency for many customers at once.
import os
bind = f"0.0.0.0:{os.getenv('PORT', '5000')}"
workers = 1
threads = int(os.getenv("THREADS", "16"))
timeout = 120
