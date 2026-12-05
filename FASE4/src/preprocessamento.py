"""
Funções de pré-processamento do projeto CardioIA - Fase 4.

Este arquivo é usado pelos notebooks (treino) e pelo app Flask (inferência).
Assim a imagem enviada na aplicação passa EXATAMENTE pelo mesmo processamento
que as imagens usadas no treinamento.
"""
import os

import numpy as np
import pandas as pd
from PIL import Image


# Configurações gerais

SEED = 42
TAMANHO_IMG = 128          # imagens originais são 256x256, reduzimos para 128x128
LIMIAR_TRACO = 250         # pixel com valor < 250 (não branco) é considerado traçado
CLASSES = ["N", "S", "V", "F", "Q"]   # ordem fixa: índice 0..4 usado pelos modelos
NOMES_CLASSES = {
    "N": "Normal beat (batimento normal)",
    "S": "Supraventricular ectopic beat (ectópico supraventricular)",
    "V": "Ventricular ectopic beat (ectópico ventricular)",
    "F": "Fusion beat (batimento de fusão)",
    "Q": "Unknown beat (batimento desconhecido / marca-passo)",
}
CLASSE_PARA_INDICE = {c: i for i, c in enumerate(CLASSES)}

# 1. Inventário do dataset

def listar_imagens(pasta_dataset):
    """Percorre ecg_img/{train,test}/{classe}/{subclasse}/arquivo.png e
    devolve um DataFrame com uma linha por imagem.

    O caminho é salvo de forma relativa (com "/"), para funcionar tanto no
    Windows quanto no Google Colab.
    """
    linhas = []
    for origem in ["train", "test"]:
        for classe in CLASSES:
            pasta_classe = os.path.join(pasta_dataset, origem, classe)
            if not os.path.isdir(pasta_classe):
                continue
            for subclasse in sorted(os.listdir(pasta_classe)):
                pasta_sub = os.path.join(pasta_classe, subclasse)
                for arquivo in sorted(os.listdir(pasta_sub)):
                    if arquivo.lower().endswith((".png", ".jpg", ".jpeg")):
                        linhas.append({
                            "caminho": f"{origem}/{classe}/{subclasse}/{arquivo}",
                            "origem": origem,
                            "classe": classe,
                            "subclasse": subclasse,
                        })
    return pd.DataFrame(linhas)


def verificar_imagem(caminho_completo):
    """Abre a imagem e devolve um dicionário com informações de qualidade.

    - valida: a imagem abriu sem erro?
    - em_branco: todos os pixels têm o mesmo valor (imagem sem traçado)?
    """
    info = {"valida": False, "largura": None, "altura": None,
            "modo": None, "em_branco": None}
    try:
        with Image.open(caminho_completo) as img:
            img.verify()                      # detecta arquivo corrompido
        with Image.open(caminho_completo) as img:
            info["largura"], info["altura"] = img.size
            info["modo"] = img.mode
            pixels = np.asarray(img.convert("L"))
            info["em_branco"] = bool(pixels.std() == 0)
        info["valida"] = True
    except Exception:
        pass
    return info



# 2. Divisão treino / validação / teste (70 / 15 / 15)
def dividir_dataset(df, seed=SEED):
    """Divide o DataFrame em treino (70%), validação (15%) e teste (15%),
    estratificando pela classe para manter a proporção em todos os conjuntos."""
    from sklearn.model_selection import train_test_split

    treino, resto = train_test_split(
        df, test_size=0.30, stratify=df["classe"], random_state=seed)
    validacao, teste = train_test_split(
        resto, test_size=0.50, stratify=resto["classe"], random_state=seed)

    df = df.copy()
    df.loc[treino.index, "conjunto"] = "treino"
    df.loc[validacao.index, "conjunto"] = "validacao"
    df.loc[teste.index, "conjunto"] = "teste"
    return df



# 3. Pré-processamento de UMA imagem (usado no treino e no Flask)
MARGEM = 4                 # pixels livres em volta do traçado redesenhado
ESPESSURA_LINHA = 2        # espessura fixa do traçado redesenhado (pixels)


def extrair_curva(pixels_cinza):
    """Transforma a imagem do batimento em uma curva (x, y).

    Para cada coluna da imagem que tem traçado, calcula a altura média dos
    pixels do traço. Devolve (colunas, alturas) ou None se não houver traço.
    """
    traco = pixels_cinza < LIMIAR_TRACO                 # True onde há traçado
    quantidade = traco.sum(axis=0)                      # pixels de traço por coluna
    colunas = np.nonzero(quantidade)[0]
    if len(colunas) < 2:
        return None
    indices_linhas = np.arange(traco.shape[0])[:, np.newaxis]
    alturas = (traco * indices_linhas).sum(axis=0)[colunas] / quantidade[colunas]
    return colunas.astype(np.float32), alturas.astype(np.float32)


def preprocessar_imagem(pixels_cinza):
    """Recebe uma imagem em tons de cinza (array 0-255, formato (A, L) ou
    (A, L, 1)) e devolve um array float32 (128, 128, 1) com valores 0 ou 1.

    Por que não apenas redimensionar? Na análise (notebook 01) descobri que
    as imagens da classe S foram geradas de forma diferente das demais:
    traço mais claro, mais largo na horizontal e sem a amplitude ajustada à
    moldura. A rede aprendia a reconhecer S por esse "estilo de desenho" e
    não pela forma do batimento. Por isso o traçado é RECONSTRUÍDO de forma
    padronizada para todas as imagens:

    1. Extrai a curva do batimento (altura média do traço em cada coluna).
    2. Normaliza tempo (x) e amplitude (y) para ocupar a área 128x128,
       como o próprio dataset já faz nas classes N, V, F e Q.
    3. Redesenha a curva com espessura fixa: traço = 1, fundo = 0.
    """
    from PIL import Image, ImageDraw

    pixels_cinza = np.asarray(pixels_cinza)
    if pixels_cinza.ndim == 3:
        pixels_cinza = pixels_cinza[..., 0]

    imagem = Image.new("L", (TAMANHO_IMG, TAMANHO_IMG), 0)
    curva = extrair_curva(pixels_cinza)
    if curva is not None:
        x, y = curva
        area = TAMANHO_IMG - 1 - 2 * MARGEM
        x = MARGEM + (x - x.min()) / max(x.max() - x.min(), 1e-6) * area
        y = MARGEM + (y - y.min()) / max(y.max() - y.min(), 1e-6) * area
        ImageDraw.Draw(imagem).line(list(zip(x.tolist(), y.tolist())),
                                    fill=255, width=ESPESSURA_LINHA)
    return (np.asarray(imagem, dtype=np.float32) / 255.0)[..., np.newaxis]


def carregar_imagem_pil(imagem_pil):
    """Converte uma imagem PIL (qualquer formato/cor) para o array de entrada
    do modelo, com shape (1, 128, 128, 1). Usado pela aplicação Flask."""
    cinza = np.asarray(imagem_pil.convert("L"), dtype=np.uint8)
    return preprocessar_imagem(cinza)[np.newaxis, ...]



# 4. Pipeline tf.data (carrega as imagens em lotes, sem ocupar toda a RAM)
def criar_dataset(df, pasta_dataset, batch_size=64, embaralhar=False, seed=SEED):
    """Cria um tf.data.Dataset que lê as imagens do disco em lotes.

    - embaralhar=True apenas no treino; validação e teste mantêm a ordem do
      CSV (necessário para comparar os dois modelos imagem a imagem).
    """
    import tensorflow as tf

    caminhos = [os.path.join(pasta_dataset, c) for c in df["caminho"]]
    rotulos = df["classe"].map(CLASSE_PARA_INDICE).values.astype("int32")

    def ler_arquivo(caminho):
        # executado em Python puro (Pillow + NumPy) dentro do pipeline
        with Image.open(caminho.decode("utf-8")) as img:
            return preprocessar_imagem(np.asarray(img.convert("L")))

    def ler(caminho, rotulo):
        img = tf.numpy_function(ler_arquivo, [caminho], tf.float32)
        img = tf.ensure_shape(img, (TAMANHO_IMG, TAMANHO_IMG, 1))
        return img, rotulo

    ds = tf.data.Dataset.from_tensor_slices((caminhos, rotulos))
    if embaralhar:
        # Embaralha a lista COMPLETA de caminhos (só texto, é barato) ANTES de
        # ler as imagens. Como o CSV está ordenado por classe, um buffer menor
        # que o dataset geraria lotes com uma única classe.
        ds = ds.shuffle(len(caminhos), seed=seed, reshuffle_each_iteration=True)
    ds = ds.map(ler, num_parallel_calls=tf.data.AUTOTUNE)
    return ds.batch(batch_size).prefetch(tf.data.AUTOTUNE)


def calcular_pesos_classes(rotulos_treino):
    """Calcula class_weight 'balanced' (scikit-learn): classes raras recebem
    peso maior na função de perda. Calculado SOMENTE com o conjunto de treino."""
    from sklearn.utils.class_weight import compute_class_weight

    indices = np.arange(len(CLASSES))
    pesos = compute_class_weight("balanced", classes=indices, y=rotulos_treino)
    return {int(i): float(p) for i, p in zip(indices, pesos)}
