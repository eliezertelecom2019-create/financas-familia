function enviarSaldoTecnicosTelegram() {
  // Token exclusivo do bot da I4 Telecom (@eliezer_i4_rede_bot)
  const TELEGRAM_TOKEN = "8267621905:AAHDpSJhZfq3sS9z1MC_J8QZVtQN436o7cY";
  const TELEGRAM_CHAT_ID = "1245554938";

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const abaGastos = ss.getSheetByName("Página1");
  const abaCarga = ss.getSheetByName("Carga_Tecnicos");

  if (!abaGastos || !abaCarga) {
    Logger.log("Verifique os nomes das abas: 'Página1' e 'Carga_Tecnicos'.");
    return;
  }

  const dadosCarga = abaCarga.getDataRange().getValues();
  const dadosGastos = abaGastos.getDataRange().getValues();

  let saldo = {};
  let totalGeralPorMaterial = {};

  function normalizar(txt) {
    return String(txt || "").trim().toUpperCase();
  }

  // 1. Ler ENTREGAS na aba Carga_Tecnicos (formato lista: Data, Técnico, Cidade, Material, Quantidade)
  if (dadosCarga.length > 1) {
    const cab = dadosCarga[0].map(c => normalizar(c));
    const idxTec = cab.indexOf("TÉCNICO") !== -1 ? cab.indexOf("TÉCNICO") : (cab.indexOf("TECNICO") !== -1 ? cab.indexOf("TECNICO") : 1);
    const idxMat = cab.indexOf("MATERIAL") !== -1 ? cab.indexOf("MATERIAL") : 3;
    const idxQtd = cab.indexOf("QUANTIDADE") !== -1 ? cab.indexOf("QUANTIDADE") : 4;

    for (let i = 1; i < dadosCarga.length; i++) {
      const tec = normalizar(dadosCarga[i][idxTec]);
      const mat = String(dadosCarga[i][idxMat] || "").trim();
      const qtd = parseFloat(String(dadosCarga[i][idxQtd]).replace(",", ".")) || 0;

      if (!tec || !mat) continue;
      if (!saldo[tec]) saldo[tec] = {};
      saldo[tec][mat] = (saldo[tec][mat] || 0) + qtd;
    }
  }

  // 2. Subtrair GASTOS nas OS na aba Página1 (Coluna A = Técnico, Coluna D em diante = Materiais)
  if (dadosGastos.length > 1) {
    const cabecalhoGastos = dadosGastos[0];
    for (let i = 1; i < dadosGastos.length; i++) {
      const tec = normalizar(dadosGastos[i][0]);
      if (!tec) continue;
      if (!saldo[tec]) saldo[tec] = {};

      for (let col = 3; col < cabecalhoGastos.length; col++) {
        const mat = String(cabecalhoGastos[col] || "").trim();
        if (!mat) continue;
        const qtd = parseFloat(String(dadosGastos[i][col]).replace(",", ".")) || 0;
        saldo[tec][mat] = (saldo[tec][mat] || 0) - qtd;
      }
    }
  }

  // 3. Montar mensagem por técnico
  const fuso = Session.getScriptTimeZone();
  const hoje = Utilities.formatDate(new Date(), fuso, "dd/MM/yyyy HH:mm");

  let texto = `📡 *ESTOQUE EM MÃOS DOS TÉCNICOS - I4 TELECOM*\n`;
  texto += `📅 Atualizado em: *${hoje}*\n`;
  texto += `────────────────────\n`;

  const tecnicos = Object.keys(saldo).sort();
  if (tecnicos.length === 0) {
    texto += `_Nenhum registro encontrado._`;
  } else {
    for (const tec of tecnicos) {
      texto += `\n👷 *TÉCNICO: ${tec}*\n`;
      let temItem = false;
      for (const [mat, qtd] of Object.entries(saldo[tec])) {
        if (qtd !== 0) {
          temItem = true;
          const alerta = qtd < 0 ? " ⚠️ _(Falta lançar carga)_" : "";
          texto += `• ${mat}: *${qtd}*${alerta}\n`;
          if (qtd > 0) {
            totalGeralPorMaterial[mat] = (totalGeralPorMaterial[mat] || 0) + qtd;
          }
        }
      }
      if (!temItem) {
        texto += `• _Estoque zerado em mãos._\n`;
      }
    }
  }

  const baseUrl = "https://" + "api.telegram.org/bot" + TELEGRAM_TOKEN;

  UrlFetchApp.fetch(`${baseUrl}/sendMessage`, {
    method: "post",
    payload: {
      chat_id: TELEGRAM_CHAT_ID,
      text: texto,
      parse_mode: "Markdown"
    }
  });

  // 4. Gráfico com os equipamentos/materiais restantes (excluindo cabos em metros)
  const materiaisGrafico = Object.keys(totalGeralPorMaterial);
  if (materiaisGrafico.length > 0) {
    const itensUnidade = materiaisGrafico.filter(m => !m.toUpperCase().includes("CABO"));
    const labels = itensUnidade.length > 0 ? itensUnidade : materiaisGrafico;
    const valores = labels.map(m => totalGeralPorMaterial[m]);

    const configGrafico = {
      type: "bar",
      data: {
        labels: labels,
        datasets: [{
          label: "Total em Mãos dos Técnicos (Unidades)",
          data: valores,
          backgroundColor: "#0066cc"
        }]
      }
    };
    const urlFoto = "https://" + "quickchart.io/chart?c=" + encodeURIComponent(JSON.stringify(configGrafico)) + "&w=650&h=400&bkg=white";

    UrlFetchApp.fetch(`${baseUrl}/sendPhoto`, {
      method: "post",
      payload: {
        chat_id: TELEGRAM_CHAT_ID,
        photo: urlFoto
      }
    });
  }
}
