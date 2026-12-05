"""
CardioIA - Fase 4 | Assistente Cardiológico Virtual (protótipo acadêmico)

Aplicação Flask que recebe uma imagem de ECG (um batimento), aplica o MESMO
pré-processamento usado no treino e devolve a classe prevista e as
probabilidades das 5 classes (N, S, V, F, Q).

Executar (dentro da pasta FASE4):
    python app/app.py
e abrir http://127.0.0.1:5000
"""
import json
import os
import sys

from flask import Flask, jsonify, render_template, request
from PIL import Image, UnidentifiedImageError

PASTA_FASE4 = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PASTA_FASE4)

from src.preprocessamento import CLASSES, NOMES_CLASSES, carregar_imagem_pil  # noqa: E402

EXTENSOES_PERMITIDAS = {"png", "jpg", "jpeg"}
MODELOS = {
    "cnn": {"nome": "CNN do zero", "arquivo": "cnn_ecg.keras", "prefixo": "cnn"},
    "tl": {"nome": "Transfer Learning (VGG16)", "arquivo": "transfer_learning_ecg.keras", "prefixo": "tl"},
}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024   # limite de 5 MB por upload

modelos_carregados = {}   # chave -> modelo Keras
erros_carregamento = {}   # chave -> mensagem de erro


def carregar_modelos():
    """Carrega os modelos treinados uma única vez, ao iniciar a aplicação.
    Se algum arquivo não existir ou falhar, a aplicação continua com os demais."""
    from tensorflow import keras

    for chave, info in MODELOS.items():
        caminho = os.path.join(PASTA_FASE4, "models", info["arquivo"])
        if not os.path.exists(caminho):
            erros_carregamento[chave] = f"Arquivo não encontrado: models/{info['arquivo']}"
            continue
        try:
            modelos_carregados[chave] = keras.models.load_model(caminho)
            print(f"[OK] Modelo carregado: {info['nome']}")
        except Exception as erro:   # arquivo corrompido, versão incompatível etc.
            erros_carregamento[chave] = f"Falha ao carregar {info['arquivo']}: {erro}"
    for chave, msg in erros_carregamento.items():
        print(f"[AVISO] {MODELOS[chave]['nome']}: {msg}")


def metricas_teste(prefixo):
    """Lê as métricas reais do conjunto de teste (geradas pelos notebooks)."""
    caminho = os.path.join(PASTA_FASE4, "results", "metricas", f"{prefixo}_metricas.json")
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        return {"acuracia": dados["acuracia"], "f1_macro": dados["f1_macro"]}
    except (OSError, KeyError, ValueError):
        return None


def listar_exemplos():
    pasta = os.path.join(app.static_folder, "exemplos")
    if not os.path.isdir(pasta):
        return []
    return sorted(f for f in os.listdir(pasta) if f.lower().endswith((".png", ".jpg", ".jpeg")))


def erro(mensagem, status=400):
    return jsonify({"erro": mensagem}), status


@app.route("/")
def pagina_inicial():
    modelos = [
        {"chave": chave, "nome": info["nome"], "disponivel": chave in modelos_carregados,
         "erro": erros_carregamento.get(chave), "metricas": metricas_teste(info["prefixo"])}
        for chave, info in MODELOS.items()
    ]
    return render_template("index.html", modelos=modelos, exemplos=listar_exemplos(),
                           classes=[{"sigla": c, "nome": NOMES_CLASSES[c]} for c in CLASSES])


@app.route("/prever", methods=["POST"])
def prever():
    # 1. Validação do arquivo
    arquivo = request.files.get("imagem")
    if arquivo is None or arquivo.filename == "":
        return erro("Nenhuma imagem foi enviada.")
    extensao = arquivo.filename.rsplit(".", 1)[-1].lower() if "." in arquivo.filename else ""
    if extensao not in EXTENSOES_PERMITIDAS:
        return erro("Formato não suportado. Envie uma imagem PNG ou JPG.")

    # 2. Validação do modelo escolhido
    chave = request.form.get("modelo", "cnn")
    if chave not in MODELOS:
        return erro("Modelo inválido.")
    if chave not in modelos_carregados:
        return erro(f"O modelo '{MODELOS[chave]['nome']}' não está disponível. "
                    f"{erros_carregamento.get(chave, '')}", 503)

    # 3. Leitura da imagem
    try:
        imagem = Image.open(arquivo.stream)
        imagem.load()
    except (UnidentifiedImageError, OSError):
        return erro("Não foi possível ler a imagem. O arquivo pode estar corrompido.")

    # 4. Pré-processamento (mesma função do treino) e previsão
    try:
        entrada = carregar_imagem_pil(imagem)
        probabilidades = modelos_carregados[chave].predict(entrada, verbose=0)[0]
    except Exception as falha:
        app.logger.exception("Erro na previsão")
        return erro(f"Erro ao processar a imagem: {falha}", 500)

    indice = int(probabilidades.argmax())
    return jsonify({
        "modelo": MODELOS[chave]["nome"],
        "arquivo": arquivo.filename,
        "classe_prevista": CLASSES[indice],
        "nome_classe": NOMES_CLASSES[CLASSES[indice]],
        "probabilidades": [
            {"classe": c, "nome": NOMES_CLASSES[c], "probabilidade": float(p)}
            for c, p in zip(CLASSES, probabilidades)
        ],
    })


@app.errorhandler(413)
def arquivo_grande(_):
    return erro("Arquivo muito grande. O limite é 5 MB.", 413)


# Os modelos são carregados uma única vez, quando a aplicação inicia.
carregar_modelos()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
