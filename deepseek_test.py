import os
from openai import OpenAI

# Tu API key de DeepSeek (reemplaza con la tuya)
API_KEY = "sk-3bc6896f3aaa461b94d6840a2740f8de"

# Configurar el cliente para usar DeepSeek
client = OpenAI(
    api_key=API_KEY,
    base_url="https://api.deepseek.com/v1"
)

# Hacer una pregunta a DeepSeek
response = client.chat.completions.create(
    model="deepseek-chat",
    messages=[
        {"role": "user", "content": "Hola, ¿cómo estás? Cuéntame un dato curioso."}
    ]
)

# Mostrar la respuesta
print("\n🤖 DeepSeek responde:")
print(response.choices[0].message.content)
