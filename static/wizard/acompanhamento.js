let arquivoAtual = "";

function formatarData(campo) {

// Aqui removerá tudo que não for Nº, em que \D significa qualquer caractere que não seja Nº e g significa global, para que possa ser aplicado em todo o texto, e tnão será substituído por ""
    let valor = campo.value.replace(/\D/g,"");

// Se o texto possuir mais que 8 caracteres ele o corta o limitando apenas aos 8 primeiros
    if (valor.length > 8) {
        valor = valor.slice(0,8);
    }

// Se o texto possuir mais que 4 caracteres...
    if (valor.length > 4) {

// Será feito a substituição, em que ^(\d{2}) captura os 2 primeiros digitos e os gurda no grupo 1, ^(\d{2}), dia, e assim sucessivamente, aqui siginifica que ele digitou o dia e mês, então já são exibidos as 2 barras de separação da data. Lembrando que o .* ignora qualquer outra coisa no final
        valor = valor.replace(/^(\d{2})(\d{2})(\d{1,4}).*/,"$1/$2/$3");

// Se não, caso o valor possua mais que 2 caracteres pelo menos...
    } else if (valor.length > 2) {

// Será feito a substituição, em que ^(\d{2}) captura os 2 primeiros digitos e os gurda no grupo 1, ^(\d{2}), dia, e assim sucessivamente, aqui significa que ele já escreveu o dia e começou a escrever o mês,então surge a 1º barra. Vale ressaltar que ^ obriga o javascript a analisar desde o começo do texto
        valor = valor.replace(/^(\d{2})(\d{1,2})/, "$1/$2");
    }

// Dá o valor formatado a tela do usuário
    campo.value = valor;
}

function converterDataParaISO(data) {

// Aqui match procurará uma correspondência usando uma Expressão Regular (Regex). Os ^ e $ indicam que o texto devem terminar exatamente com esse padrão pré estabelecido, sem espaço ou letras extras
// Cada \d{2} representa o uma parte da data, em seuência, dia-mês-ano
    const correspondencia = data.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);

// Se o usuário digitar algo que não seja Nº ou exceder o Nº de digitos permitidos o resultado será null
    if (!correspondencia) {
        return null;
    }

    const [, dia, mes, ano] = correspondencia;

    const diasNoMes = new Date(
        Number(ano),
        Number(mes),
        0
    ).getDate();

    if (
        Number(mes) < 1 ||
        Number(mes) > 12 ||
        Number(dia) < 1 ||
        Number(dia) > diasNoMes
    ) {
        return null;
    }

    return `${ano}-${mes}-${dia}`;
}

function carregarDados() {

    const dataDigitada = document.getElementById("data").value;
    const data = converterDataParaISO(dataDigitada);
    const turno = document.getElementById("turno").value;

// Se o usuário não escolher nem turno nem data aparecerá essa mensagem
    if (!data || !turno){
    alert("Selecione uma data e turno");
    return;
    }
    
    const botaoAtualizar = document.getElementById("btn-atualizar");
    botaoAtualizar.disabled = true;
    botaoAtualizar.textContent = "Carregando...";

    const periodoExiste = periodosDisponiveis.some(periodo => periodo.data === data && periodo.turno === turno);

    if (!periodoExiste) {
        document.getElementById("tabela-dados").innerHTML = "";

        alert("Não foi encontrada produção para essa data e turno");

        restaurarBotaoAtualizar();

        return;
    }

    const parametros = new URLSearchParams({
        data: data,
        turno: turno
    });

    fetch("/dados-acompanhamento?" + parametros.toString())

// Transforma a resposta que vier em uma linguagem que o javascript entenda, json
    .then(resposta => resposta.json())

    .then(resultado => {

// Se ocorrer um erro nessa parte será enviada uma mensagem de erro para ambos
        if (resultado.erro || resultado.Erro) {

            // restaurarBotaoAtualizar();
            alert(resultado.erro || resultado.Erro);
            return;
        }

        const tabela = document.getElementById("tabela-dados");

// Pega a página HTML e apaga o conteúdo dele, isso serve para quando formos mudar de data ou turno
        tabela.innerHTML = "";

// Aqui ele recebeu uma lista das linhas em que ele passará linha por linha num loop (serve para criar uma linha "tr" para cada linha do Excel)
        resultado.dados.forEach(item => {

// É criada uma linha de tabela em branco
            const tr = document.createElement("tr");

// Aqui, caso haja 2 despachos, por exemplo, ele guardará em despacho o 2º valor que será null por ter sido o que não foi cancelado, ou seja, um pallet atual que foi despachado, e não um antigo.
// O item.despachos acessa a lista de despachos do pallet, o ?. verifica se existe uma lista antes de tentar acessar a lista der despachos do pallet e o .find() procura um elemento que atenda uma condição
            const despachoAtivo = item.despachos?.find(despacho => despacho.cancelado_em === null);

            const colunas = [

                item.pedido,
                item.odp,
                despachoAtivo?.horario ??"", // Aqui diz, se existir um operador ativo pegue seu horario, já o operador ?? é chamado de nullish coalescing, cuja sua função é, caso o objeto da esquerda não possua valor ou seja vazio ele é substituído pelo da direita
                item.numero_pallet,

// Nesses trechos deixamos o ? pois, como podem certas partes retornarem vazias esse operador evita de dar erro com, nesse caso, retornando null
                item.pesagem?.peso_liquido,
                item.pesagem?.peso_bruto,
                item.pesagem?.peso_palete,
                item.pesagem?.peso_total,
                item.pesagem?.op_material,
                item.pesagem?.op_tubete,

                item.cliente,
                item.padrao,
                item.filme,
                item.peso_tubete,
                item.observacoes,

                item.operador,
                item.maquina,
                item.meta,

                "", // OdP do histórico da pesagem
                "", // Pallet da pesagem 
                "", // Data da pesagem
                "", // Hora da pesagem
                item.identificador,
                "", // Ação
                "", // valor anterior
                "", // Novo valor
                "" // Despachante
            ];

// ForEach percorre cada valor da lista
            colunas.forEach(valor => {

// Aqui estamos criando uma célula HTML
                const td = document.createElement("td");

// Aqui estamos inserindo o conteúdo dentro dessa célula
                td.textContent = valor ?? "";

// Aqui estamos adicionando a celula à linha da tabela
                tr.appendChild(td);
            });

// Aqui estamos adicionando a linha completa na tabela
            tabela.appendChild(tr);
        });

// Aqui criamos uma lista vazio de historicos
        const historicos = [];

// resultado recebe a resposta do servidor, dados contém as ocorrências da produção, forEach é métodoque percorre cada elemento de uma lista e item => é a função que será executada pra cada elemento em que item representa a ocorrência que está sendo analisada naquele momento
        resultado.dados.forEach(item => {

// Aqui funciona da mesma maneira só que pro histórico, a única diferença é que ? significa que a função só continua se item.historico existir e não for null ou undefined
            item.historico?.forEach(registro => {

// Aqui o .push() adiciona um novo elemento ao final da lista historicos, que no caso, esses elementos são obtidos através do ... que faz uma cópia do objeto registro pra um novo objeto mais a coleta da OdP, numero_pallet e identificador. Ou seja, todos esses dados ficam guardados numa variável só
                historicos.push({
                    ...registro,
                    odp: item.odp,
                    numero_pallet: item.numero_pallet,
                    identificador: item.identificador
                });
            });
        });

// Aqui o .sort() organiza os elementos de uma lista, em que "a" representa um registro da compração e "b" da outra. Essa comparação serve pra decidir quem vai ir primeiro
        historicos.sort((a, b) => {

// Aqui é feito o cálculo de diferença
            const diferenca = new Date(a.criado_em) - new Date(b.criado_em);

// Caso não haja diferença ele simplesmente retorna o valor da diferença para ordenar os registros
            if (diferenca !== 0) {
                return diferenca;
            }

// Caso 2 ocorr~encias sejam registradas ao mesmo tempo a que tiver o menor ID é aparece primeiro   
            return a.id - b.id;
        });

// agora que todos os historicos estão reunidos e ordenados percorreremos cada um deles em que o registro representa o histórico atual e cada registro ganhará uma linha na tabela
        historicos.forEach(registro => {

// Aqui o tr representa a linha
            const tr = document.createElement("tr");

            const dataHora = new Date(registro.criado_em);

// transforma a data e hora no formato brasileiro
            const data = dataHora.toLocaleDateString("pt-BR");

            const hora = dataHora.toLocaleTimeString("pt-BR");

            const colunas = [

                "", // Pedido
                "", // OdP
                "", // Despacho
                "", // Nº do Pallet

                "", // Peso Líquido
                "", // peso Bruto
                "", // peso Pallet
                "", // peso total
                "", // Op Materiaç
                "", // Op Tubete

                "", // Cliente
                "", // Padão
                "", // Filme
                "", // Peso Tubete
                "", // Observações

                "", // Operador
                "", // Máquina
                "", // Meta

                registro.odp,
                registro.numero_pallet,
                data,
                hora,

                registro.identificador,

                `${registro.acao} - ${registro.campo_alterado}`,
                registro.valor_anterior,
                registro.valor_novo,

                "" // Despachante
            ];

// Aqui percorreremos cada elemento da lista colunas e em valor é o conteúdo de uma célula
            colunas.forEach(valor => {

// Pra cada valor criamos uma célula vazia, td representa uma célula
                const td = document.createElement("td");

// Colocamos o conteúdo dentro da célula, é bom lembrar que ?? faz com que caso valor seja null ou undefined será utilizado "" no lugar
                td.textContent = valor ?? "";

// adiciona a célula na linha que criamos anteriormente
                tr.appendChild(td);
            });

// Adiciona a linha à tabela
            tabela.appendChild(tr);
        });

    })
    
    .catch(erro => {
        console.error(erro);
        alert("Erro ao carregar os dados.");
    })

// Deixamos o restaurarBotaoAtualizar() no finally() pois assim ele será executado independente de ter sido um su8cesso ou fracasso, assim evitando repetições desnecessárias
    .finally(() => {
        restaurarBotaoAtualizar();
    });
}

function restaurarBotaoAtualizar(){
    const botaoAtualizar = document.getElementById("btn-atualizar");

    botaoAtualizar.disabled = false;
    botaoAtualizar.textContent = "🔄 Atualizar";
}

function baixarExcel() {

    const dataDigitada = document.getElementById("data").value;
    const data = converterDataParaISO(dataDigitada);
    const turno = document.getElementById("turno").value;

// Serve para, caso arquivoatual esteja vazio, mandar essa mensagem
    if (!data || ! turno) {
        alert("Selecione uma data e um turno.");
        return;
    }

    const parametros = new URLSearchParams({
        data: data,
        turno: turno
    });
// Navega até a rota de download
    window.location.href = "/baixar-acompanhamento?" + parametros.toString(); // substitui a palavra que tiver depois do = pelo valor de parametros
}

function carregarOpcoes(){
    fetch("/opcoes-acompanhamento")

// Aqui pegamos o valor que for recebido e transformamos em json
    .then(resposta => resposta.json())

    .then(resultado => {

// Aqui guardaremos o valor recebido dentro de periodosDisponiveis
       periodosDisponiveis = resultado.periodos;

        const campoTurno = document.getElementById("turno");

// Essa parte serve para que a opção do campo do turno não recarregue toda vez esses mesmos turnos ficando uma lista gigante pra escolher de Manhã e Noite várias e várias vez, ficando limitado a só 1 de cada
        campoTurno.innerHTML = "";

// Guardará em data arquivosDisponíveis, que, através do .map, pegará da lista que receber só as turnos e porá em arquivos (graças ao new set() nenhuma das turnos pegas será duplicada e o ... transforma o Set em uma lista normal de volta que poderemos usar, isso por que o Set transforma a lista em um objeto conjunto)
        const turnos = ["Manhã","Noite"];

// ForEach é "para cada", ou seja, para cada turno única recebida, adicione em campoData, mas para isso foi criada uma opção visual para põr no menu (o 1° é o texto que o usuário lê e o 2° é o que é enviado ao servidor)
        turnos.forEach(turno => {
            campoTurno.add(new Option(turno,turno))
        });
    })

// Se der qualquer problema com o servidor ou relacionado aparece a mensagem de erro
    .catch(erro => {
        console.error(erro);
        alert("Erro ao carregar as opções")
    });
}

// Essa função serve para quando selecionar data e turno a página mostrar a planilha na mesma hora ao invés de 
function carregarSeletorCompleto(){
    const data = document.getElementById("data").value;
    const turno = document.getElementById("turno").value;

    if (data && turno){
        carregarDados();
    }
}

document.getElementById("data").addEventListener("change", carregarSeletorCompleto);
document.getElementById("data").addEventListener("input", function() {formatarData(this);})

document.getElementById("turno").addEventListener("change", carregarSeletorCompleto);


// Assim que a página web carregar essa função será ativada
carregarOpcoes();