import qrcode
import os

from servicos.entradas.armazenamento import pasta_arquivos

# O texto servirá como parâmetro no lugar de texto_qr onde ODP, data, turno e operador são parâmetros obrigatórios pois são eles que nos ajudarão a encontrar o caminho até ao arquivo, aba e linha onde está nossa odp
def gerar_qrcode(texto,identificador_ordem,operador):

# Pegue o conteúdo recebido em odp e transforme-o em uma imagem de QR Code.
        qr = qrcode.make(texto)

        identificador_limpo = identificador_ordem.strip().replace("/","-")

        operario = operador.strip()

 # Aqui você aproveitou a própria ODP para criar um nome único para a imagem       
        nome = f"QR_{identificador_limpo}_{operario}.png"

        caminho = os.path.join(pasta_arquivos(), nome)

# Agora a imagem que está na variável qr é realmente gravada no computador
        qr.save(caminho)

# A função não retorna o QR Code em si. Ela retorna o endereço onde a imagem foi salva
        return caminho

def interpretar_qrcode(identificador,rastreabilidade):
        dados = rastreabilidade[identificador]

        print(f"ODP: {dados['odp']}")
        print(f"OPERADOR: {dados['operador']}")
        print(f"DATA: {dados['data']}")
        print(f"TURNO: {dados["turno"]}")

        return dados




	