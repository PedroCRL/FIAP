# FIAP - Faculdade de Informática e Administração Paulista

<p align="center">
<a href="https://www.fiap.com.br/"><img src="../assets/logo-fiap.png" alt="FIAP - Faculdade de Informática e Administração Paulista" border="0" width="40%" height="40%"></a>
</p>

<br>

## 👨‍🎓 Autor do Repositório:

- <a href="https://www.linkedin.com/in/pedro-carvalho-cea-149658137/">Pedro Carvalho Rocha Lima</a>

# CardioIA — Fase 4 | Assistente Cardiológico Virtual com CNN

Nesta fase do CardioIA a ideia foi usar **visão computacional** para classificar imagens de batimentos cardíacos de ECG em cinco classes (padrão AAMI), comparando uma **CNN feita do zero** com um modelo de **Transfer Learning (VGG16)**, e mostrar o resultado em uma aplicação web simples feita com **Flask**.

## O que o projeto faz

1. **Pré-processamento:** analisa o dataset `ecg_img`, remove imagens inválidas, reconstrói o traçado de forma padronizada (128×128, preto e branco) e divide os dados em treino/validação/teste (70/15/15).
2. **CNN do zero:** rede convolucional simples (4 blocos Conv2D + MaxPooling, GlobalAveragePooling, Dense, Dropout, Softmax).
3. **Transfer Learning:** VGG16 pré-treinada no ImageNet, com classificador novo e fine-tuning do último bloco.
4. **Comparação:** acurácia, precisão, recall, F1, matriz de confusão e tempo de treino, com as mesmas imagens de teste.
5. **Assistente virtual (Flask):** upload de uma imagem de ECG, escolha do modelo e exibição da classe prevista com as probabilidades das 5 classes.

| Classe | Descrição                                       |
| ------ | ----------------------------------------------- |
| N      | Normal beat (batimento normal)                  |
| S      | Supraventricular ectopic beat                   |
| V      | Ventricular ectopic beat                        |
| F      | Fusion beat                                     |
| Q      | Unknown beat (inclui batimentos de marca-passo) |

## 📁 Estrutura de pastas

```text
FASE4/
├── ecg_img/                 # dataset (não versionado no GitHub, ver "Dataset")
├── src/
│   ├── preprocessamento.py  # funções de pré-processamento (usadas no treino e no Flask)
│   └── avaliacao.py         # métricas, gráficos e matriz de confusão
├── notebooks/
│   ├── 01_analise_dataset.ipynb
│   ├── 02_pre_processamento.ipynb
│   ├── 03_cnn_do_zero.ipynb
│   └── 04_transfer_learning.ipynb   # inclui a comparação entre os modelos
├── data/
│   ├── inventario_imagens.csv       # uma linha por arquivo + verificação de qualidade
│   └── divisao_dataset.csv          # divisão treino/validação/teste (caminhos)
├── models/
│   ├── cnn_ecg.keras
│   └── transfer_learning_ecg.keras
├── results/
│   ├── metricas/            # JSON, classification report, histórico, comparação
│   ├── graficos/            # distribuição, antes/depois, curvas de treino, comparação
│   └── matrizes_confusao/
├── app/
│   ├── app.py               # backend Flask
│   ├── templates/index.html
│   └── static/              # style.css, script.js e imagens de exemplo
├── reports/relatorio_fase4.md
├── requirements.txt
└── README.md
```

## Dataset

Base pública do Kaggle **ECG Images** (gerada a partir da MIT-BIH Arrhythmia), a mesma levantada na Fase 1. O dataset deve ficar em `FASE4/ecg_img/` com a estrutura original:

```text
ecg_img/{train,test}/{N,S,V,F,Q}/{subclasse}/*.png
```

A cópia local usada neste projeto tem **54.613 imagens** (54.603 válidas), e não as 109.445 informadas no enunciado: a maior parte da subpasta `N/N` não estava presente. Os detalhes estão no notebook 01 e no relatório.

## Como rodar

### 1. Ambiente local (Windows)

```bash
cd FASE4
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Notebooks

Executar na ordem: `01` → `02` → `03` → `04`. O notebook 02 gera `data/divisao_dataset.csv`, usado pelos notebooks 03 e 04.

**No Google Colab (recomendado para o treino, com GPU):**

1. Compacte a pasta `ecg_img` como `ecg_img.zip`.
2. Envie a pasta `FASE4` (sem `ecg_img`) e o `ecg_img.zip` para `Meu Drive/FASE4/`.
3. Abra o notebook no Colab, selecione _Ambiente de execução → Alterar tipo → GPU_ e execute.
   A primeira célula monta o Drive e extrai o zip para `/content` automaticamente.
   Se o projeto estiver em outra pasta do Drive, ajuste `PASTA_PROJETO` na primeira célula.

**Localmente:** `jupyter notebook` dentro da pasta `FASE4/notebooks`. O treino em CPU funciona, mas é lento (ver resultados).

### 3. Aplicação Flask

```bash
cd FASE4
.venv\Scripts\activate
python app/app.py
```

Abra **http://127.0.0.1:5000**, envie uma imagem de batimento (PNG/JPG) ou clique em uma das imagens de exemplo, escolha o modelo e clique em **Classificar batimento**.

Os modelos são carregados de `models/` (o da VGG16 foi salvo novamente sem o estado do otimizador, passando de 117 MB para 59 MB, abaixo do limite de 100 MB do GitHub, com previsões idênticas). Se algum arquivo estiver faltando, ele aparece como indisponível na tela e a aplicação continua funcionando com o outro.

## 📊 Resultados

Avaliação no **mesmo conjunto de teste** (8.191 imagens, 15% do dataset), com treino em **CPU** (sem GPU):

| Métrica              |              CNN do zero | Transfer Learning (VGG16) |
| -------------------- | -----------------------: | ------------------------: |
| Acurácia             |               **0,9862** |                    0,9554 |
| Acurácia balanceada  |               **0,9618** |                    0,9459 |
| Precisão macro       |               **0,9439** |                    0,8369 |
| Recall macro         |               **0,9618** |                    0,9459 |
| F1 macro             |               **0,9520** |                    0,8798 |
| Tempo de treinamento | **76,8 min** (18 épocas) |  222,3 min (4 + 3 épocas) |

| Classe | Recall CNN | Recall VGG16 |    F1 CNN | F1 VGG16 |
| ------ | ---------: | -----------: | --------: | -------: |
| S      |  **0,974** |        0,926 | **0,983** |    0,825 |
| V      |  **0,966** |        0,960 | **0,969** |    0,947 |
| F      |      0,883 |    **0,900** | **0,822** |    0,669 |

- A **CNN do zero** foi melhor e é o modelo padrão da aplicação. A classe **F (fusão)** é a mais difícil para os dois modelos.
- A VGG16 treinou só 7 épocas por limitação de hardware (~30 min por época em CPU). Por isso, a comparação favorece a CNN.

**Atenção aos números:**

- A divisão foi feita por batimento, porque o dataset não identifica pacientes. Batimentos do mesmo paciente aparecem no treino e no teste, então as métricas são **otimistas**.
- Na análise descobri que as imagens da classe S foram geradas de forma diferente das demais, e isso permitia "acertar" S só pelo estilo do desenho. O pré-processamento reconstrói o traçado para eliminar essa diferença.

Os detalhes estão no [relatório técnico](reports/relatorio_fase4.md).
