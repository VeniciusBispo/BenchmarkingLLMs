import asyncio
import os
import pandas as pd
import mlflow
import time
from datetime import datetime
from src.orchestrator import orchestrator
from src.config import DEFAULT_MODELS, EXPERIMENT_NAME
from src.ingestion import ingestor
from src.renderer import renderer
from src.validator import validator
from src.evaluator import evaluator

# Configuração do Dataset de Ouro (Exemplo)
# Em um cenário real, estes seriam caminhos para PDFs reais
GOLDEN_DATASET = [
    {"pdf_path": "data/ata_reuniao_01.pdf", "titulo": "Reunião de Diretoria Q1"},
    {"pdf_path": "data/ata_reuniao_02.pdf", "titulo": "Alinhamento Técnico Projeto X"}
]

async def run_benchmark():
    print(f"--- Iniciando Benchmark: {EXPERIMENT_NAME} ---")
    mlflow.set_experiment(EXPERIMENT_NAME)
    
    all_results = []
    
    # Criar pasta de dados se não existir (para o exemplo)
    os.makedirs("data", exist_ok=True)
    os.makedirs("output", exist_ok=True)

    for model in DEFAULT_MODELS:
        print(f"\n>>> Avaliando Modelo: {model}")
        
        model_stats = {
            "Modelo": model,
            "Custo Total": 0.0,
            "Sucessos LaTeX": 0,
            "Notas Semânticas": [],
            "Indices Alucinação": [],
            "Total Testes": len(GOLDEN_DATASET)
        }

        for entry in GOLDEN_DATASET:
            run_name = f"{model.replace('/', '-')}-{datetime.now().strftime('%H%M%S')}"
            
            with mlflow.start_run(run_name=run_name, nested=True) as run:
                try:
                    # 1. Ingestão (M2)
                    # Nota: Como não temos PDFs reais, vamos simular a extração se o arquivo não existir
                    if not os.path.exists(entry["pdf_path"]):
                        print(f"Aviso: PDF {entry['pdf_path']} não encontrado. Simulando extração...")
                        raw_content = f"Conteúdo extraído da {entry['titulo']}. Participantes: Alice, Bob. Decisão: Aprovado o plano."
                    else:
                        extracted = ingestor.process_ata(entry["pdf_path"])
                        raw_content = extracted["raw_content"]

                    # 2. Chamada ao LLM (M1)
                    prompt = f"Com base no seguinte texto extraído de uma ata, gere um resumo estruturado para um template LaTeX:\n\n{raw_content}"
                    messages = [{"role": "user", "content": prompt}]
                    
                    llm_res = await orchestrator.call_llm(model=model, messages=messages, temperature=0.3)
                    
                    if llm_res["status"] == "error":
                        raise Exception(llm_res["error"])

                    # 3. Geração de Amostras para Alucinação (M4)
                    stochastic_samples = await orchestrator.generate_stochastic_samples(
                        n=3, model=model, messages=messages, temperature=0.8
                    )

                    # 4. Renderização LaTeX (M2)
                    # Simulando a extração de variáveis da resposta do LLM para o template
                    # Em uma implementação completa, o LLM retornaria um JSON ou formato fixo
                    context = {
                        "titulo": entry["titulo"],
                        "data": datetime.now().strftime("%d/%m/%Y"),
                        "participantes": ["Alice", "Bob"], # Simulado
                        "decisoes": llm_res["content"]
                    }
                    tex_content = renderer.render("ata_template.tex", context)

                    # 5. Validação Técnica (M3)
                    val_res = validator.check_integrity(tex_content, run_id=run.info.run_id)
                    if val_res["status"] == "Success":
                        model_stats["Sucessos LaTeX"] += 1

                    # 6. Avaliação Qualitativa (M4)
                    eval_res = evaluator.run_suite(
                        gerado=llm_res["content"],
                        gabarito=raw_content,
                    )

                    consistency_scores = [
                        evaluator.calcula_cosseno(llm_res["content"], sample)
                        for sample in stochastic_samples
                    ]
                    hallucination_consistency = (
                        sum(consistency_scores) / len(consistency_scores)
                        if consistency_scores
                        else 0.0
                    )

                    # Coletar Métricas
                    model_stats["Custo Total"] += llm_res.get("cost", 0)
                    model_stats["Notas Semânticas"].append(eval_res["cosine_sim"])
                    model_stats["Indices Alucinação"].append(hallucination_consistency)

                    # Logar resultados adicionais no MLflow
                    mlflow.log_metric("semantic_score", eval_res["cosine_sim"])
                    mlflow.log_metric("levenshtein_sim", eval_res["levenshtein_sim"])
                    mlflow.log_metric("hallucination_consistency", hallucination_consistency)

                except Exception as e:
                    print(f"Erro no pipeline para {model}: {e}")
                    mlflow.log_param("error", str(e))

        # Consolidar estatísticas do modelo
        avg_semantic = sum(model_stats["Notas Semânticas"]) / len(model_stats["Notas Semânticas"]) if model_stats["Notas Semânticas"] else 0
        avg_hallucination = sum(model_stats["Indices Alucinação"]) / len(model_stats["Indices Alucinação"]) if model_stats["Indices Alucinação"] else 0
        success_rate = (model_stats["Sucessos LaTeX"] / model_stats["Total Testes"]) * 100

        all_results.append({
            "Modelo": model,
            "Custo Total (USD)": f"{model_stats['Custo Total']:.6f}",
            "Taxa Sucesso LaTeX": f"{success_rate:.1f}%",
            "Nota Semântica Média": f"{avg_semantic:.2f}",
            "Índice de Alucinação (Consistência)": f"{avg_hallucination:.4f}"
        })

    # Gerar Relatório Final (M5)
    df = pd.DataFrame(all_results)
    print("\n--- Relatório Comparativo Final ---")
    print(df.to_string(index=False))

    # Exportar e salvar artefato
    report_path = "output/benchmark_comparison.csv"
    df.to_csv(report_path, index=False)
    
    with mlflow.start_run(run_name="FINAL_REPORT"):
        mlflow.log_artifact(report_path)
        print(f"\nRelatório exportado para {report_path} e salvo no MLflow.")

if __name__ == "__main__":
    asyncio.run(run_benchmark())
