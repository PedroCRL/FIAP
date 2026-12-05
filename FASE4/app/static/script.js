// CardioIA — Fase 4 | lógica da interface (sem bibliotecas externas)

const campoArquivo = document.getElementById("campo-arquivo");
const areaUpload = document.getElementById("area-upload");
const previa = document.getElementById("previa");
const textoUpload = document.getElementById("texto-upload");
const nomeArquivo = document.getElementById("nome-arquivo");
const botao = document.getElementById("botao-classificar");

const estadoVazio = document.getElementById("estado-vazio");
const mensagemErro = document.getElementById("mensagem-erro");
const resultado = document.getElementById("resultado");

let arquivoSelecionado = null;

// Seleciona automaticamente o primeiro modelo disponível
const primeiroModelo = document.querySelector('input[name="modelo"]:not(:disabled)');
if (primeiroModelo) primeiroModelo.checked = true;

function selecionarArquivo(arquivo) {
  if (!arquivo) return;
  if (!/\.(png|jpe?g)$/i.test(arquivo.name)) {
    mostrarErro("Formato não suportado. Envie uma imagem PNG ou JPG.");
    return;
  }
  arquivoSelecionado = arquivo;
  previa.src = URL.createObjectURL(arquivo);
  previa.hidden = false;
  textoUpload.hidden = true;
  nomeArquivo.textContent = `Imagem enviada: ${arquivo.name}`;
  botao.disabled = !primeiroModelo;
  limparResultado();
}

campoArquivo.addEventListener("change", () => selecionarArquivo(campoArquivo.files[0]));

// Arrastar e soltar
["dragenter", "dragover"].forEach((evento) =>
  areaUpload.addEventListener(evento, (e) => { e.preventDefault(); areaUpload.classList.add("arrastando"); }));
["dragleave", "drop"].forEach((evento) =>
  areaUpload.addEventListener(evento, (e) => { e.preventDefault(); areaUpload.classList.remove("arrastando"); }));
areaUpload.addEventListener("drop", (e) => selecionarArquivo(e.dataTransfer.files[0]));

// Imagens de exemplo: baixa o arquivo e trata como se fosse um upload
document.querySelectorAll(".exemplo").forEach((botaoExemplo) => {
  botaoExemplo.addEventListener("click", async () => {
    const nome = botaoExemplo.dataset.arquivo;
    const resposta = await fetch(`/static/exemplos/${nome}`);
    const blob = await resposta.blob();
    selecionarArquivo(new File([blob], nome, { type: blob.type }));
  });
});

botao.addEventListener("click", async () => {
  if (!arquivoSelecionado) return;
  const modelo = document.querySelector('input[name="modelo"]:checked');
  if (!modelo) { mostrarErro("Nenhum modelo disponível."); return; }

  const dados = new FormData();
  dados.append("imagem", arquivoSelecionado);
  dados.append("modelo", modelo.value);

  botao.disabled = true;
  botao.textContent = "Classificando...";
  try {
    const resposta = await fetch("/prever", { method: "POST", body: dados });
    const json = await resposta.json();
    if (!resposta.ok) throw new Error(json.erro || "Erro desconhecido.");
    mostrarResultado(json);
  } catch (erro) {
    mostrarErro(erro.message);
  } finally {
    botao.disabled = false;
    botao.textContent = "Classificar batimento";
  }
});

function porcentagem(valor) {
  return `${(valor * 100).toFixed(1).replace(".", ",")}%`;
}

function limparResultado() {
  resultado.hidden = true;
  mensagemErro.hidden = true;
  estadoVazio.hidden = false;
}

function mostrarErro(mensagem) {
  estadoVazio.hidden = true;
  resultado.hidden = true;
  mensagemErro.textContent = mensagem;
  mensagemErro.hidden = false;
}

function mostrarResultado(dados) {
  estadoVazio.hidden = true;
  mensagemErro.hidden = true;
  resultado.hidden = false;

  const prevista = dados.probabilidades.find((p) => p.classe === dados.classe_prevista);
  document.getElementById("sigla-prevista").textContent = dados.classe_prevista;
  document.getElementById("nome-previsto").textContent = dados.nome_classe;
  document.getElementById("confianca").textContent = `Probabilidade: ${porcentagem(prevista.probabilidade)}`;
  document.getElementById("modelo-usado").textContent =
    `Modelo utilizado: ${dados.modelo} · arquivo: ${dados.arquivo}. Resultado experimental, sem valor diagnóstico.`;

  // Gráfico de barras: uma barra por classe, destaque para a classe prevista
  const grafico = document.getElementById("grafico");
  const tabela = document.getElementById("tabela-corpo");
  grafico.innerHTML = "";
  tabela.innerHTML = "";
  dados.probabilidades.forEach((p) => {
    const ehPrevista = p.classe === dados.classe_prevista;
    const linha = document.createElement("div");
    linha.className = "linha-barra" + (ehPrevista ? " prevista" : "");
    linha.title = `${p.classe} — ${p.nome}: ${porcentagem(p.probabilidade)}`;
    linha.innerHTML = `
      <span class="classe">${p.classe}</span>
      <div class="trilho"><div class="preenchimento"></div></div>
      <span class="valor">${porcentagem(p.probabilidade)}</span>`;
    grafico.appendChild(linha);
    // anima a barra depois de inserida
    requestAnimationFrame(() => {
      linha.querySelector(".preenchimento").style.width = `${Math.max(p.probabilidade * 100, 0.5)}%`;
    });

    const tr = document.createElement("tr");
    if (ehPrevista) tr.className = "prevista";
    tr.innerHTML = `<td>${p.classe}</td><td>${p.nome}</td><td class="num">${porcentagem(p.probabilidade)}</td>`;
    tabela.appendChild(tr);
  });
}
