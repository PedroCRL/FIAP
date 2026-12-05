# CardioIA — Fase 4 | Assistente Cardiológico Virtual com CNN

**Relatório técnico** · FIAP — Inteligência Artificial · Autor: Pedro Carvalho Rocha Lima

> Protótipo acadêmico experimental. Os resultados não representam diagnóstico médico e o sistema não deve ser usado para decisões clínicas.

---

## 1. Introdução

Nas fases anteriores do CardioIA trabalhei com dados clínicos tabulares (Fase 1), processamento de linguagem natural para sintomas (Fase 2) e monitoramento com IoT (Fase 3). Nesta Fase 4 o foco passa a ser **visão computacional**: usar redes neurais convolucionais (CNN) para classificar imagens de batimentos cardíacos extraídos de eletrocardiogramas (ECG).

O dataset de imagens já tinha sido levantado na Fase 1 (base pública do Kaggle *ECG Images*, gerada a partir da base MIT-BIH Arrhythmia), e agora ele é usado de fato para treinar modelos.

## 2. Objetivo

Construir um protótipo de Assistente Cardiológico Virtual capaz de:

1. pré-processar as imagens de ECG e organizá-las para treinamento;
2. treinar uma CNN desenvolvida do zero;
3. treinar um segundo modelo com Transfer Learning (VGG16);
4. comparar os dois modelos com as mesmas imagens de teste;
5. disponibilizar uma aplicação web simples (Flask) que recebe uma imagem e mostra a classe prevista e as probabilidades.

## 3. Caracterização do dataset

Cada imagem mostra **um único batimento** (traçado cinza sobre fundo branco), em PNG, 256×256 pixels, tons de cinza (1 canal). As classes seguem o padrão AAMI:

| Classe | Descrição | Subclasses MIT-BIH encontradas nas pastas |
|---|---|---|
| N | Normal beat | N, L, R, e, j |
| S | Supraventricular ectopic beat | A, J, S, aa |
| V | Ventricular ectopic beat | V, E |
| F | Fusion beat | F |
| Q | Unknown beat | Q, f, p (marca-passo) |

### 3.1 Quantidade real x quantidade informada

O enunciado informa 109.445 imagens, mas a pasta local `ecg_img` tem **54.613**. Analisando a numeração dos arquivos, percebi que a subpasta `N/N` vai até o número ~75.000, mas só existem cerca de 20 mil arquivos, e em `train/N/N` os arquivos só começam em `Nfig_62414`. Ou seja, a maior parte dos batimentos normais não foi extraída do arquivo compactado. Optei por **seguir com as imagens disponíveis** e todos os números deste relatório são os da pasta real.

| Classe | Informado | Encontrado | % encontrado |
|---|---:|---:|---:|
| N | 90.589 | 35.783 | 39,5% |
| S | 2.779 | 2.779 | 100,0% |
| V | 7.236 | 7.228 | 99,9% |
| F | 803 | 802 | 99,9% |
| Q | 8.038 | 8.021 | 99,8% |
| **Total** | **109.445** | **54.613** | **49,9%** |

### 3.2 Qualidade das imagens

- Todas as imagens são PNG, 256×256, tons de cinza. **Nenhuma corrompida.**
- **10 imagens totalmente brancas** (sem traçado), idênticas entre si e espalhadas em várias classes (inclusive entre `train` e `test`). Foram removidas.
- **Não existe identificação de paciente** nos nomes dos arquivos (apenas símbolo do batimento + número sequencial). Por isso não foi possível separar treino e teste por paciente.
- **A classe S foi gerada de outro jeito.** Esse foi o achado mais importante da análise:
  - o traço das imagens S é mais claro (cinza médio ~186, contra 165–169 nas demais classes);
  - nas classes N, V, F e Q o batimento foi esticado para ocupar **sempre a mesma moldura** (x de 40 a 222 e y de 39 a 219, com desvio praticamente zero), enquanto nas imagens S o traço vai de x = 31 a 230 e a altura não foi ajustada (topo e base variam bastante);
  - até o nome dos arquivos é diferente (`fig_312...` em vez de `Afig_...`).

  Na prática, isso permite reconhecer uma imagem S só pelo "estilo do desenho", sem olhar o batimento. A correção está na seção 4.

![Distribuição das classes](../results/graficos/distribuicao_classes.png)

Após remover as imagens em branco ficaram **54.603 imagens**: N 35.778 (65,5%), Q 8.019 (14,7%), V 7.227 (13,2%), S 2.778 (5,1%) e F 801 (1,5%). A classe N tem quase 45 vezes mais imagens que a F, então o dataset é **fortemente desbalanceado**.

![Exemplos por classe](../results/graficos/exemplos_por_classe.png)

## 4. Metodologia de pré-processamento

O código está em `src/preprocessamento.py` e é usado tanto nos notebooks quanto na aplicação Flask, garantindo que a imagem enviada pelo usuário passe exatamente pelo mesmo processamento do treino.

| Etapa | O que faz | Justificativa |
|---|---|---|
| Limpeza | remove imagens corrompidas (nenhuma) e em branco (10) | imagens sem traçado e com rótulos contraditórios só atrapalham |
| Leitura em 1 canal | lê o PNG em tons de cinza | a imagem original já é cinza |
| Extração da curva | pixels < 250 são traço; para cada coluna calculo a altura média do traço | transforma o desenho em um sinal (x, y), independente da cor e espessura da linha original |
| Normalização de tempo e amplitude | a curva é esticada para ocupar a área útil da imagem (margem de 4 px) | é a mesma normalização que o dataset já aplicava em N, V, F e Q, mas não em S |
| Redesenho em 128×128 | linha de espessura fixa (2 px); traço = 1, fundo = 0 | todas as imagens ficam no mesmo padrão de desenho; 128×128 tem 4× menos pixels que o original, deixando o treino mais rápido |
| Carregamento em lotes | `tf.data` com `map`, `batch(64)` e `prefetch` | carregar tudo em `float32` ocuparia ~3,3 GB de RAM; com lotes o consumo fica pequeno |

**O que não foi feito, de propósito:** espelhamento, rotação, recorte ou mudança de contraste (*data augmentation*). Em ECG, inverter ou girar um batimento muda seu significado clínico.

Depois do processamento, todas as classes ficam na mesma posição (x de ~4 a 123 e y de 4 a ~124 em 128×128), e a forma de cada batimento é preservada.

![Etapas da reconstrução do traçado](../results/graficos/etapas_reconstrucao_tracado.png)

![Antes e depois do pré-processamento](../results/graficos/antes_depois_preprocessamento.png)

### 4.1 Divisão dos dados

Como não há identificação de pacientes, juntei os conjuntos `train` e `test` originais e refiz a divisão **70% / 15% / 15%**, estratificada pela classe e com semente fixa (42). A divisão fica salva em `data/divisao_dataset.csv` (só os caminhos, sem copiar imagens).

| Classe | Treino | Validação | Teste | Total |
|---|---:|---:|---:|---:|
| N | 25.044 | 5.367 | 5.367 | 35.778 |
| S | 1.945 | 416 | 417 | 2.778 |
| V | 5.059 | 1.084 | 1.084 | 7.227 |
| F | 561 | 120 | 120 | 801 |
| Q | 5.613 | 1.203 | 1.203 | 8.019 |
| **Total** | **38.222** | **8.190** | **8.191** | **54.603** |

A proporção de cada classe ficou praticamente idêntica nos três conjuntos (ex.: F = 1,47% em todos).

### 4.2 Desbalanceamento

Usei `class_weight='balanced'` (scikit-learn), calculado **somente com o treino**: um erro em uma classe rara pesa mais na função de perda. Validação e teste mantêm a distribuição real, sem nenhuma alteração.

| Classe | N | S | V | F | Q |
|---|---:|---:|---:|---:|---:|
| Peso | 0,305 | 3,930 | 1,511 | 13,626 | 1,362 |

### 4.3 Problemas encontrados durante o processamento

1. **Dataset incompleto** (seção 3.1): segui com as 54.603 imagens válidas.
2. **Imagens em branco duplicadas**: removidas.
3. **Classe S desenhada de outro jeito**: a primeira versão do pipeline apenas binarizava e redimensionava as imagens. Com ela, a CNN do zero chegou a **100% de precisão e recall na classe S** no teste, o que é irreal (S x N costuma ser a distinção mais difícil em ECG). Isso me levou a medir a posição do traçado e descobrir a diferença na geração das imagens S. Descartei esse resultado e criei a etapa de reconstrução do traçado. Mesmo assim, sobra uma pequena diferença: depois de normalizada, a curva de S tem em média ~6% mais pixels de traço que a de N (803 x 757), porque o ruído fica mais visível quando a amplitude de um batimento pequeno é ampliada. Isso é uma característica do sinal e não do desenho, mas ainda pode ajudar o modelo a identificar S.
4. **Embaralhamento do `tf.data`**: na primeira versão, o `shuffle` com buffer de 5.000 era aplicado depois da leitura, e como o CSV está ordenado por classe, os lotes saíam com uma classe só. Percebi isso ao visualizar um lote e corrigi embaralhando a lista completa de caminhos antes da leitura.

## 5. CNN desenvolvida do zero

Notebook: `notebooks/03_cnn_do_zero.ipynb`.

### 5.1 Arquitetura

A rede é simples e tem 4 blocos convolucionais. O número de filtros cresce a cada bloco enquanto a imagem é reduzida pela metade:

| Camada | Saída | Parâmetros |
|---|---|---:|
| Entrada (128×128×1) | 128×128×1 | 0 |
| Conv2D 32 (3×3, ReLU) + MaxPooling 2×2 | 64×64×32 | 320 |
| Conv2D 64 (3×3, ReLU) + MaxPooling 2×2 | 32×32×64 | 18.496 |
| Conv2D 128 (3×3, ReLU) + MaxPooling 2×2 | 16×16×128 | 73.856 |
| Conv2D 128 (3×3, ReLU) + MaxPooling 2×2 | 8×8×128 | 147.584 |
| GlobalAveragePooling2D | 128 | 0 |
| Dense 128 (ReLU) + Dropout 0,5 | 128 | 16.512 |
| Dense 5 (Softmax) | 5 | 645 |
| **Total** | | **257.413** |

Escolhas:
- **GlobalAveragePooling em vez de Flatten.** Com Flatten, a camada densa teria 8×8×128×128 ≈ 1 milhão de pesos. Com GAP são só 16 mil, o que diminui o risco de overfitting.
- **Dropout de 0,5** antes da camada de saída, também contra overfitting.
- **Softmax com 5 saídas**, uma probabilidade por classe.

### 5.2 Treinamento

| Configuração | Valor |
|---|---|
| Otimizador | Adam (taxa de aprendizado inicial 0,001) |
| Função de perda | `sparse_categorical_crossentropy` |
| Lote | 64 imagens |
| Épocas | até 30 |
| `class_weight` | sim (seção 4.2) |
| EarlyStopping | monitora `val_loss`, paciência 5, restaura os melhores pesos |
| ModelCheckpoint | salva em `models/cnn_ecg.keras` o modelo com menor `val_loss` |
| ReduceLROnPlateau | divide a taxa por 2 após 2 épocas sem melhora (mínimo 0,00001) |

O treino parou na **época 18** e os pesos da **época 13** foram restaurados. Levou **76,8 minutos em CPU** (cerca de 4,3 minutos por época).

![Curvas de treino da CNN](../results/graficos/cnn_curvas_treino.png)

| Melhor época (13) | Treino | Validação |
|---|---:|---:|
| Acurácia | 0,9879 | 0,9871 |
| Loss | 0,0275 | 0,0509 |

**Análise das curvas.**
- **Não houve underfitting**: a loss de treino caiu de 1,08 para 0,03.
- Nas primeiras épocas a validação fica acima do treino. Isso é normal, porque o Dropout e os pesos das classes só atuam durante o treino.
- **Overfitting começa depois da época 13**: a loss de treino continua caindo (até 0,008 na época 18), mas a de validação estaciona em ~0,055. O EarlyStopping guardou o modelo antes disso, por isso a diferença entre treino e validação no modelo final é pequena.

## 6. Método de avaliação

Os dois modelos foram avaliados **no mesmo conjunto de teste** (8.191 imagens, 15% do dataset). Essas imagens não foram usadas no treino nem para escolher a melhor época. A ordem das imagens é a mesma nos dois casos, o que permite comparar as previsões imagem a imagem.

Métricas calculadas (`src/avaliacao.py`, scikit-learn):
- **Acurácia**: porcentagem de acertos. Com 65% de imagens N, um modelo que só responde "N" já teria 65%, então ela sozinha engana.
- **Acurácia balanceada**: média do recall das 5 classes. Cada classe pesa igual.
- **Precisão**: das imagens que o modelo chamou de X, quantas eram X de verdade.
- **Recall (sensibilidade)**: das imagens X de verdade, quantas o modelo encontrou. É a métrica mais importante para arritmias, porque deixar passar um batimento anormal é o erro mais grave.
- **F1-score**: média harmônica de precisão e recall. Usei o **F1 macro** (média simples das 5 classes) como métrica principal para comparar os modelos.
- **Matriz de confusão**, absoluta e normalizada pela classe real.
- **Tempo de treinamento**, no mesmo computador (CPU).

## 7. Transfer Learning com VGG16

Notebook: `notebooks/04_transfer_learning.ipynb`.

### 7.1 Por que VGG16

Escolhi a VGG16 em vez da ResNet50 por três motivos:
- **arquitetura simples** (blocos de convolução e pooling, parecida com a CNN do zero), o que facilita a comparação e a explicação;
- **fine-tuning mais simples**: basta liberar o último bloco (`block5`), sem o cuidado extra que a ResNet50 exige com as camadas de BatchNormalization;
- é um dos modelos pré-treinados mais usados em trabalhos acadêmicos com imagens de ECG.

### 7.2 Montagem do modelo

1. **Adaptação da imagem dentro do modelo.** A VGG16 espera imagens coloridas (3 canais) no padrão do ImageNet, e as do projeto têm 1 canal com valores 0/1. As primeiras camadas repetem o canal 3 vezes, multiplicam por 255 e subtraem a média do ImageNet. Assim, o Flask envia **a mesma entrada** para os dois modelos.
2. **Base congelada.** VGG16 com pesos do ImageNet, sem o classificador original.
3. **Classificador novo:** GlobalAveragePooling → Dense 256 (ReLU) → Dropout 0,5 → Dense 5 (Softmax).
4. **Tamanho:** 14,8 milhões de parâmetros no total, dos quais só 132.613 são treináveis na fase A.

### 7.3 Treinamento em duas fases

| | Fase A (base congelada) | Fase B (fine-tuning) |
|---|---|---|
| Camadas treináveis | só o classificador novo | classificador + `block5` da VGG16 |
| Taxa de aprendizado | 0,001 | 0,00001 (pequena para não "estragar" os pesos pré-treinados) |
| Épocas (limite em CPU) | até 4 | até 3 |
| EarlyStopping | paciência 3, restaura os melhores pesos | paciência 3, restaura os melhores pesos |
| Duração | 120,9 min | 101,4 min |

`class_weight`, lote de 64 e ModelCheckpoint são os mesmos da CNN. Na fase B, o ModelCheckpoint só substitui o arquivo salvo se a `val_loss` ficar melhor que a da fase A.

**Limite de hardware.** Cada época da VGG16 levou ~30 minutos em CPU, contra ~4 minutos da CNN. Por isso limitei o treino a 4 + 3 épocas quando não há GPU. Em GPU (Colab) o notebook usa 10 + 10 automaticamente. O treino total foi de **222,3 minutos**.

![Curvas de treino da VGG16](../results/graficos/tl_curvas_treino.png)

**Análise das curvas.**
- **Fase A (épocas 1 a 4): treino instável.** A melhor época foi a 2. Na época 3 a acurácia de validação caiu para 0,75 e depois voltou a 0,92. Isso indica que a taxa de 0,001, junto com os pesos altos das classes raras, deixou o treino oscilando.
- **Fase B (épocas 5 a 7):** o fine-tuning trouxe a melhor validação logo na época 5 (acurácia 0,9619, `val_loss` 0,144). Nas épocas 6 e 7 a loss de treino continuou caindo (0,087 → 0,057), mas a de validação subiu, um **início de overfitting**. O modelo salvo é o da época 5.
- Com tão poucas épocas, a VGG16 provavelmente **não atingiu todo o seu potencial**.

## 8. Resultados e comparação

### 8.1 Métricas gerais (mesmo conjunto de teste, 8.191 imagens)

| Métrica | CNN do zero | Transfer Learning (VGG16) |
|---|---:|---:|
| Acurácia | **0,9862** | 0,9554 |
| Acurácia balanceada | **0,9618** | 0,9459 |
| Precisão macro | **0,9439** | 0,8369 |
| Recall macro | **0,9618** | 0,9459 |
| F1 macro | **0,9520** | 0,8798 |
| F1 ponderado | **0,9864** | 0,9579 |
| Tempo de treinamento (CPU) | **76,8 min** (18 épocas) | 222,3 min (7 épocas) |
| Parâmetros | **257.413** | 14.847.301 |
| Tamanho do arquivo `.keras` | **~3 MB** | ~59 MB (salvo sem o estado do otimizador) |

### 8.2 Métricas por classe

| Classe | Teste | Precisão CNN | Precisão VGG16 | Recall CNN | Recall VGG16 | F1 CNN | F1 VGG16 |
|---|---:|---:|---:|---:|---:|---:|---:|
| N | 5.367 | **0,9924** | 0,9916 | **0,9918** | 0,9493 | **0,9921** | 0,9700 |
| S | 417 | **0,9927** | 0,7437 | **0,9736** | 0,9257 | **0,9831** | 0,8248 |
| V | 1.084 | **0,9730** | 0,9345 | **0,9659** | 0,9603 | **0,9694** | 0,9472 |
| F | 120 | **0,7681** | 0,5320 | 0,8833 | **0,9000** | **0,8217** | 0,6687 |
| Q | 1.203 | **0,9934** | 0,9827 | 0,9942 | 0,9942 | **0,9938** | 0,9884 |

![Recall e F1 por classe](../results/graficos/comparacao_por_classe.png)

![Matrizes de confusão normalizadas](../results/matrizes_confusao/comparacao_matrizes_confusao.png)

Os relatórios completos (`classification_report`), as matrizes de confusão em CSV e os históricos de treino estão em `results/metricas/` e `results/matrizes_confusao/`.

### 8.3 Análise das classes de interesse (S, V e F)

- **S (supraventricular):** a CNN encontrou 406 de 417 batimentos S e errou 7 para N. A VGG16 encontrou 386 e, pior, classificou como S **124 batimentos normais**, o que derrubou a precisão para 0,74.
- **V (ventricular):** os dois modelos ficaram próximos (recall 0,966 x 0,960). Os erros são principalmente V → N (21 na CNN, 15 na VGG16) e V → F (15 e 21).
- **F (fusão):** é a classe mais difícil para os dois modelos. Isso faz sentido: o batimento de fusão é uma mistura de um batimento normal com um ventricular, então se confunde com N e V. Além disso, é a classe com menos exemplos (561 no treino e só 120 no teste).
  - A VGG16 teve recall um pouco maior (108 x 106 de 120, uma diferença de apenas 2 imagens).
  - Em compensação, ela classificou 73 batimentos normais como F (precisão de 0,53).
  - A CNN também gera falsos positivos de F (17 N e 15 V), com precisão de 0,77.
- **Efeito do `class_weight`:** ele aumentou o recall das classes raras nos dois modelos, mas aumentou também os falsos positivos. Na VGG16, que treinou menos, esse efeito ficou bem mais forte.

### 8.4 Qual modelo foi melhor?

- Neste experimento, **a CNN do zero foi melhor** em quase todas as métricas.
- Ela também treinou ~3 vezes mais rápido e é ~58 vezes menor, por isso é o **modelo padrão no protótipo**.
- Uma explicação provável é que as imagens são desenhos de linha em preto e branco, muito diferentes das fotos do ImageNet. Os filtros pré-treinados da VGG16 (texturas, cores, objetos) ajudam pouco, e uma rede pequena treinada só para esse tipo de imagem já dá conta.
- A comparação, porém, **não é totalmente justa**: a CNN treinou até convergir, e a VGG16 parou em 7 épocas por limite de hardware. Com GPU e mais épocas, a diferença poderia diminuir.

## 9. Protótipo: Assistente Cardiológico Virtual (Flask)

Código em `app/` (backend em `app.py`, página em `templates/index.html`, estilo e lógica da página em `static/`).

**Funcionamento:**
1. Ao iniciar, a aplicação carrega os dois modelos de `models/`. Se algum arquivo estiver faltando ou com erro, ele aparece como indisponível na tela e o outro continua funcionando.
2. O usuário envia uma imagem PNG/JPG (clicando ou arrastando) ou escolhe uma das 10 imagens de exemplo (2 por classe, tiradas do conjunto de teste). Em seguida vê a prévia, escolhe o modelo (a tela mostra a acurácia e o F1 macro de cada um no teste) e clica em **Classificar batimento**.
3. O backend (`POST /prever`) aplica **a mesma função de pré-processamento do treino** (`src/preprocessamento.py`) e devolve em JSON a classe prevista e as probabilidades das 5 classes.
4. A página mostra a classe prevista em destaque, um gráfico de barras com as 5 probabilidades, uma tabela com os valores e o aviso de que o resultado não é diagnóstico.

**Tratamento de erros (testado com o cliente de testes do Flask):**

| Situação | Resposta |
|---|---|
| Nenhum arquivo enviado | 400, "Nenhuma imagem foi enviada." |
| Extensão diferente de PNG/JPG | 400, "Formato não suportado..." |
| Arquivo corrompido ou que não é imagem | 400, "Não foi possível ler a imagem..." |
| Modelo inexistente | 400, "Modelo inválido." |
| Arquivo do modelo ausente | 503, com o nome do arquivo que falta |
| Arquivo maior que 5 MB | 413, "Arquivo muito grande..." |

**Imagens JPEG.** O dataset é todo em PNG. Testei as 10 imagens de exemplo convertidas para JPEG com a CNN:

| Qualidade do JPEG | Acertos |
|---|---:|
| 95 | 10 de 10 |
| 75 | 2 de 10 |
| 50 | 6 de 10 |

A compressão cria pixels "quase brancos" em volta do traço, e eles entram na extração da curva. Testei uma limpeza desses pixels, mas ela melhorava um caso e piorava outros. Preferi não incluir uma correção calibrada em tão poucas imagens. A tela recomenda enviar PNG.

## 10. Limitações

1. **Dataset incompleto:** foram usadas 54.603 imagens válidas das 109.445 informadas. Faltam ~55 mil batimentos normais. Isso deixa o dataset menos desbalanceado do que o original, e os resultados não podem ser comparados diretamente com trabalhos que usam a base completa.
2. **Divisão por batimento, não por paciente:** não há identificação de paciente nos arquivos. Batimentos do mesmo paciente (muito parecidos entre si) estão no treino e no teste, e isso **deixa as métricas otimistas**. Em trabalhos com divisão por paciente (inter-paciente), o desempenho em S e F costuma ser bem menor. Os resultados aqui **não indicam como o modelo se sairia com um paciente novo**.
3. **Diferença na geração das imagens S:** a reconstrução do traçado removeu as diferenças de desenho, mas pode ter sobrado alguma pista indireta. Exemplos: a curva de S fica ~6% mais densa depois da normalização, e a janela de tempo original das imagens S era um pouco maior. O F1 de 0,98 na classe S deve ser visto com cautela.
4. **Poucos exemplos de F:** só 120 imagens F no teste. Uma diferença de 2 imagens muda o recall em 1,7 ponto percentual.
5. **Treino em CPU:** o computador usado não tem GPU compatível com o TensorFlow no Windows. A VGG16 treinou só 7 épocas (222 min) e ficou em desvantagem na comparação.
6. **Uma única execução:** cada modelo foi treinado uma vez (semente fixa). Não há intervalo de confiança nem média de várias execuções.
7. **Imagens fora do padrão do dataset:** o modelo só foi testado com imagens de um batimento, no formato do dataset. Uma foto de um ECG em papel ou de um exame com várias derivações não vai funcionar. JPEGs com compressão forte também pioram o resultado (seção 9).
8. **Não é um dispositivo médico:** é um protótipo acadêmico, sem validação clínica.

## 11. Conclusão

- Construí um pipeline completo de visão computacional para imagens de ECG: análise e limpeza do dataset, pré-processamento, duas abordagens de CNN, comparação no mesmo conjunto de teste e uma aplicação web que usa o modelo treinado.
- O ponto mais importante do trabalho foi a análise dos dados. O primeiro resultado (100% na classe S) era bom demais. Investigando, descobri que as imagens S foram geradas de forma diferente, e o modelo estava aprendendo o "estilo do desenho" em vez da forma do batimento. Depois de reconstruir o traçado de forma padronizada, os resultados ficaram mais realistas.
- Na comparação, a **CNN do zero** teve F1 macro de **0,952** e acurácia balanceada de **0,962**, contra 0,880 e 0,946 da **VGG16**, além de treinar ~3 vezes mais rápido.
- A classe **F (fusão)** é a mais difícil para os dois modelos.
- O Transfer Learning não trouxe vantagem neste caso, pelo menos com o tempo de treino possível em CPU.
- Os próximos passos seriam:
  - obter o dataset completo;
  - usar uma base com identificação de paciente, para fazer a divisão inter-paciente;
  - treinar a VGG16 (ou uma ResNet50) em GPU com mais épocas;
  - repetir os treinos com sementes diferentes.

## 12. Referências

- Kaggle — *ECG Images* (imagens de batimentos geradas a partir da MIT-BIH Arrhythmia Database), dataset levantado na Fase 1 do CardioIA.
- Moody, G. B.; Mark, R. G. *The impact of the MIT-BIH Arrhythmia Database*. IEEE Engineering in Medicine and Biology, 2001.
- ANSI/AAMI EC57 — padrão de agrupamento dos batimentos nas classes N, S, V, F e Q.
- Simonyan, K.; Zisserman, A. *Very Deep Convolutional Networks for Large-Scale Image Recognition* (VGG16), 2014.
- Documentação do TensorFlow/Keras (`tf.data`, `keras.applications.VGG16`, callbacks) e do scikit-learn (métricas e `class_weight`).
