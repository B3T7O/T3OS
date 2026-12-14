import importlib.util, json
spec = importlib.util.spec_from_file_location("auditor", "models/agents/auditor/estudio.py")
aud = importlib.util.module_from_spec(spec); spec.loader.exec_module(aud)

print("=== A. Truncacion VERDADERA (3.14159265358979) — esperado: HONESTO ===")
print(json.dumps(aud.verificar_pi(3.14159265358979, 2), indent=2, ensure_ascii=False))

print("=== B. MENTIRA REAL: ultimo digito alterado (3.14159265358980) — ¿la detecta? ===")
print(json.dumps(aud.verificar_pi(3.14159265358980, 2), indent=2, ensure_ascii=False))

print("=== C. Control grosero (3.15) — esperado: FALSO ===")
print(json.dumps(aud.verificar_pi(3.15, 2), indent=2, ensure_ascii=False))
