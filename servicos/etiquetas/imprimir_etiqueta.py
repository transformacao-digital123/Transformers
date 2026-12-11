import os

# Procura uma variável de ambiente chamada AMBIENTE, se estiver no Render ele irá receber render, se não receber nada irá preencher como local por estar no ambiente local
AMBIENTE = os.getenv("AMBIENTE", "local")

def imprimir_etiqueta(caminho):

# Aqui, se o AMBIENTE for diferente de local, ele apenas não retorna nada e segue pra parte do programa que imprimi quando é ambiente Render
    if AMBIENTE != "local":
        return

# Os imports são feitos aqui porque, caso seja ambientes Render (Linux) eles não são importados e assim evitando problemas, mas se o programa chegar até aqui significa que é AMBIENTE local, então eles são importados
    import win32api
    import win32print


    print("CAMINHO:", os.path.abspath(caminho))
    print("ARQUIVO EXISTE?", os.path.exists(caminho))

# Esse comando pega a impressora com o nome ELGIN L42PRO FULL
    impressora = "ELGIN L42PRO FULL"

    print("IMPRESSORA:", impressora)

# Aqui o p[2] é um comando do win32print.EnumPrinters que revela o nome da impressora, se usasse outros Nº poderia adiquirir dados diferente de nome, então é feito um laço de repetiçãoem que p pega cada impressora encontrada na posição 2 "p[2]"
# Aqui usaremos ou um ou outro dependendo do que for requerido através do |, que significa "E/SOMAR" que funcionará como um filtro juntando os 2 tipos de busca em um só, se for PRINTER_ENUM_LOCAL, pra quando a impressora está conectada diretamente no seu PC por cabo USB ou meios virtuais como "Microsoft Print to PDF", ou PRINTER_ENUM_CONNECTIONS, que pede impressoras conectadas via rede ou cabo de rede
    impressoras = [
        p[2] for p in win32print.EnumPrinters(
            win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        )
    ]

# Aqui é verificado se a impressora ELGIN L42PRO FULL está ligada/instalada na lista de impressora, se não estiver é mandado uma mensagem de erro
    if impressora not in impressoras:
        raise RuntimeError(
            f"Impressora não encontrada {impressora}"
        )

# Aqui é feito uma última checagem pra ver se o arquivo que será mandado pra imprimir é válido, caso contrário é enviado uma mensagem de erro
    if not os.path.isfile(caminho):
        raise FileNotFoundError(caminho)

# O win32api.ShellExecute serve para acessar através da API do Windows a impressora padrão e executar os seguintes comandos:
# O 0 representa que aquele comando não precisa que seja dada importância a ele, no caso, o win32api.ShellExecute têm 6 exigências, e no caso apenas dissemos que essas, que são de abrir a janela da impressão, e a de abrir qualquer outra janela praauxiliar no processo, como bloco de notas, não são necessários aqui
# printto, diferente de print, que mandaria imprimir na que tivesse padrão, envia pra especificada
# Os aerqivos exatos serão abertos
# As aspas duplas no nome da impressora é pra garantir que o Windows não se confunda com espaços internos no nome
# E aqui define a pasta onde o arquivo está
    resultado = win32api.ShellExecute(
        0,
        "printto",
        os.path.abspath(caminho),
        f'"{impressora}"',
        os.path.dirname(os.path.abspath(caminho)),
        0
    )

    print("RETORNO DO WINDOWS: ", resultado)

    if resultado <= 32:
        raise RuntimeError(f"Falha ao enviar arquivo para imp0ressão: {resultado}")