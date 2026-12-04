import os
import tempfile

# Never use a developer's real credentials or vector store during tests.
os.environ["APP_MODE"] = "demo"
os.environ["NEO4J_PW"] = "test-only-not-a-real-password"
os.environ["CHROMA_PATH"] = tempfile.mkdtemp(prefix="horyzonty-tests-")
os.environ["ANONYMIZED_TELEMETRY"] = "False"
os.environ["OPENWEATHERMAP_API_KEY"] = ""
os.environ["AMADEUS_API_KEY"] = ""
os.environ["AMADEUS_API_SECRET"] = ""
