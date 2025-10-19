

MODEL_PATH = os.path.join(os.path.dirname(__file__), 'dynamic_speed_limit_model.pkl')
model = joblib.load(MODEL_PATH)