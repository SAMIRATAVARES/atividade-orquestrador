import os
import json
import time
from flask import Flask, request, jsonify
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# Inicialização do Cliente Groq
groq_key = os.getenv("GROQ_API_KEY")
groq_client = Groq(api_key=groq_key) if groq_key else None

SPOKE_PROMPT = """
Você é um agente de triagem de borda ultra-rápido.
Analise o texto e responda EXCLUSIVAMENTE em JSON com este formato:
{
  "severity": "CRITICAL",
  "category": "área do problema",
  "affected_component": "componente afetado",
  "tags": ["tag1", "tag2"]
}
"""

HUB_PROMPT = """
Você é um especialista analista de TI.
Com base no texto do incidente e no pré-diagnóstico, forneça a análise final.
Responda EXCLUSIVAMENTE em JSON com este formato:
{
  "root_cause_analysis": "explicação detalhada da causa raiz",
  "executive_summary": "resumo direto para a diretoria",
  "recommended_actions": ["Ação 1", "Ação 2", "Ação 3"]
}
"""

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "Servidor Rodando!", "provider": "Groq Cloud"}), 200

@app.route("/api/v1/orchestrate", methods=["POST"])
def orchestrate():
    if not groq_client:
        return jsonify({"error": "GROQ_API_KEY não configurada no servidor"}), 500

    data = request.get_json(silent=True) or {}
    raw_text = data.get("raw_text", "")
    event_id = data.get("event_id", "EVT-001")

    if not raw_text:
        return jsonify({"error": "Envie o campo 'raw_text'"}), 400

    try:
        # 1. SPOKE (Modelo Leve e Rápido)
        t0_spoke = time.time()
        spoke_res = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SPOKE_PROMPT},
                {"role": "user", "content": raw_text}
            ],
            response_format={"type": "json_object"}
        )
        spoke_latency = int((time.time() - t0_spoke) * 1000)
        spoke_data = json.loads(spoke_res.choices[0].message.content)

        # 2. HUB (Modelo Robusto)
        t0_hub = time.time()
        hub_res = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": HUB_PROMPT},
                {"role": "user", "content": f"Texto: {raw_text}\nTriagem: {json.dumps(spoke_data)}"}
            ],
            response_format={"type": "json_object"}
        )
        hub_latency = int((time.time() - t0_hub) * 1000)
        hub_data = json.loads(hub_res.choices[0].message.content)

        return jsonify({
            "event_id": event_id,
            "performance": {
                "spoke_latency_ms": spoke_latency,
                "hub_latency_ms": hub_latency,
                "total_latency_ms": spoke_latency + hub_latency
            },
            "spoke_analysis": spoke_data,
            "hub_synthesis": hub_data
        }), 200

    except Exception as e:
        return jsonify({"error": f"Falha na execução dos agentes: {str(e)}"}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
