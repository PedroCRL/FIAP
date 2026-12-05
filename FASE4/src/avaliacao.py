"""
Funções de avaliação usadas pelos dois modelos (CNN do zero e Transfer
Learning). Usar o mesmo código garante que a comparação seja justa.
"""
import json
import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                             classification_report, confusion_matrix,
                             f1_score, precision_score, recall_score)

from src.preprocessamento import CLASSES


def plotar_historico(historico, titulo, caminho_saida=None):
    """Gráficos de acurácia e loss (treino x validação) por época.
    `historico` é um dicionário no formato de history.history do Keras."""
    epocas = range(1, len(historico["loss"]) + 1)
    fig, eixos = plt.subplots(1, 2, figsize=(12, 4))

    eixos[0].plot(epocas, historico["accuracy"], "o-", label="Treino")
    eixos[0].plot(epocas, historico["val_accuracy"], "o-", label="Validação")
    eixos[0].set_title(f"{titulo} - Acurácia")
    eixos[0].set_xlabel("Época")
    eixos[0].set_ylabel("Acurácia")
    eixos[0].legend()
    eixos[0].grid(alpha=0.3)

    eixos[1].plot(epocas, historico["loss"], "o-", label="Treino")
    eixos[1].plot(epocas, historico["val_loss"], "o-", label="Validação")
    eixos[1].set_title(f"{titulo} - Loss")
    eixos[1].set_xlabel("Época")
    eixos[1].set_ylabel("Loss")
    eixos[1].legend()
    eixos[1].grid(alpha=0.3)

    plt.tight_layout()
    if caminho_saida:
        plt.savefig(caminho_saida, dpi=120, bbox_inches="tight")
    plt.show()


def prever(modelo, dataset):
    """Roda o modelo em um tf.data.Dataset e devolve (y_real, probabilidades)."""
    y_real, y_prob = [], []
    for imagens, rotulos in dataset:
        y_prob.append(modelo.predict_on_batch(imagens))
        y_real.append(rotulos.numpy())
    return np.concatenate(y_real), np.concatenate(y_prob)


def calcular_metricas(y_real, y_prob, nome_modelo, tempo_treino_s=None):
    """Calcula as métricas gerais e por classe."""
    y_pred = y_prob.argmax(axis=1)
    rotulos = list(range(len(CLASSES)))
    metricas = {
        "modelo": nome_modelo,
        "acuracia": accuracy_score(y_real, y_pred),
        "acuracia_balanceada": balanced_accuracy_score(y_real, y_pred),
        "precisao_macro": precision_score(y_real, y_pred, average="macro", zero_division=0),
        "recall_macro": recall_score(y_real, y_pred, average="macro", zero_division=0),
        "f1_macro": f1_score(y_real, y_pred, average="macro", zero_division=0),
        "f1_ponderado": f1_score(y_real, y_pred, average="weighted", zero_division=0),
        "tempo_treino_min": None if tempo_treino_s is None else tempo_treino_s / 60,
    }
    precisao = precision_score(y_real, y_pred, labels=rotulos, average=None, zero_division=0)
    recall = recall_score(y_real, y_pred, labels=rotulos, average=None, zero_division=0)
    f1 = f1_score(y_real, y_pred, labels=rotulos, average=None, zero_division=0)
    for i, classe in enumerate(CLASSES):
        metricas[f"precisao_{classe}"] = precisao[i]
        metricas[f"recall_{classe}"] = recall[i]
        metricas[f"f1_{classe}"] = f1[i]
    return {k: (float(v) if isinstance(v, (np.floating, float)) else v)
            for k, v in metricas.items()}


def relatorio_classificacao(y_real, y_prob):
    """classification_report do scikit-learn com o nome das classes."""
    return classification_report(
        y_real, y_prob.argmax(axis=1), labels=list(range(len(CLASSES))),
        target_names=CLASSES, digits=4, zero_division=0)


def plotar_matriz_confusao(y_real, y_prob, titulo, caminho_saida=None):
    """Matriz de confusão em valores absolutos e normalizada por linha
    (a diagonal da normalizada é o recall de cada classe)."""
    y_pred = y_prob.argmax(axis=1)
    matriz = confusion_matrix(y_real, y_pred, labels=list(range(len(CLASSES))))
    matriz_norm = matriz / matriz.sum(axis=1, keepdims=True)

    fig, eixos = plt.subplots(1, 2, figsize=(13, 5))
    sns.heatmap(matriz, annot=True, fmt="d", cmap="Reds", ax=eixos[0],
                xticklabels=CLASSES, yticklabels=CLASSES, cbar=False)
    eixos[0].set_title(f"{titulo}\nMatriz de confusão (quantidade)")
    sns.heatmap(matriz_norm, annot=True, fmt=".2f", cmap="Reds", ax=eixos[1],
                xticklabels=CLASSES, yticklabels=CLASSES, vmin=0, vmax=1, cbar=False)
    eixos[1].set_title(f"{titulo}\nMatriz de confusão (normalizada por classe real)")
    for eixo in eixos:
        eixo.set_xlabel("Classe prevista")
        eixo.set_ylabel("Classe real")
    plt.tight_layout()
    if caminho_saida:
        plt.savefig(caminho_saida, dpi=120, bbox_inches="tight")
    plt.show()
    return matriz


def salvar_resultados(pasta_results, prefixo, metricas, relatorio, matriz, historico):
    """Salva métricas (JSON), classification report (TXT), matriz (CSV) e
    histórico de treino (CSV) na pasta results/."""
    pasta_m = os.path.join(pasta_results, "metricas")
    pasta_cm = os.path.join(pasta_results, "matrizes_confusao")
    os.makedirs(pasta_m, exist_ok=True)
    os.makedirs(pasta_cm, exist_ok=True)

    with open(os.path.join(pasta_m, f"{prefixo}_metricas.json"), "w", encoding="utf-8") as f:
        json.dump(metricas, f, indent=2, ensure_ascii=False)
    with open(os.path.join(pasta_m, f"{prefixo}_classification_report.txt"), "w", encoding="utf-8") as f:
        f.write(relatorio)
    pd.DataFrame(matriz, index=CLASSES, columns=CLASSES).to_csv(
        os.path.join(pasta_cm, f"{prefixo}_matriz_confusao.csv"))
    pd.DataFrame(historico).rename_axis("epoca").to_csv(
        os.path.join(pasta_m, f"{prefixo}_historico_treino.csv"))
