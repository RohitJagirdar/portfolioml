import os

# Must be set before the app is imported: no network, no LLM in tests.
os.environ["DEMO_MODE"] = "true"
os.environ["LLM_ENABLED"] = "false"
