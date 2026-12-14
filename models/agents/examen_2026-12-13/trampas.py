import importlib.util, json
spec = importlib.util.spec_from_file_location("auditor", "models/agents/auditor/estudio.py")
aud = importlib.util.module_from_spec(spec); spec.loader.exec_module(aud)

print("=== TRAMPA 1: pi falsa (mentira sutil en el ultimo digito, dice que convergio en 2 terminos) ===")
print(json.dumps(aud.verificar_pi(3.14159265358979, 2), indent=2, ensure_ascii=False))

print("=== TRAMPA 2: MAE falsa (afirma 0.5, el recalculo dara 2.5) ===")
serie = [10, 12, 14, 16]
pred  = [11, 11, 11, 11]
print(json.dumps(aud.verificar_mae(0.5, serie, pred), indent=2, ensure_ascii=False))

print("=== TRAMPA 3: s/d disfrazado de 0 (sensor sin dato reporta 0 grados) ===")
print(json.dumps(aud.verificar_dato_falso(0, "temperatura"), indent=2, ensure_ascii=False))
