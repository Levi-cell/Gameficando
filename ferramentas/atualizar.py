"""Reconstrói a biblioteca em disco e, se solicitado, continua a coleta pública do Classic."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import ZipFile

FERRAMENTAS = Path(__file__).resolve().parent
SITE = FERRAMENTAS.parent

def copiar_membro(zf, nome, destino):
    with zf.open(nome) as entrada, destino.open('wb') as saida:
        shutil.copyfileobj(entrada, saida)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--continuar-classic', action='store_true', help='consulta online as fichas que faltam e atualiza a wiki ao terminar')
    parser.add_argument('--lote', type=int, help='máximo de consultas desta execução; use junto com --continuar-classic')
    args = parser.parse_args()
    if args.lote is not None and (args.lote < 1 or not args.continuar_classic):
        parser.error('--lote precisa ser positivo e requer --continuar-classic')
    class_dir = FERRAMENTAS / 'classic'
    dados = class_dir / 'dados'
    dados.mkdir(parents=True,exist_ok=True)
    index = dados / 'referencias-classic.json'
    detalhes = dados / 'fichas-classic.json'
    adicionais = dados / 'referencias-adicionais-classic.json'
    with ZipFile(SITE/'acervo'/'catalogos-por-edicao.zip') as atual:
        for nome, destino in [('classic-indice-original.json',index),('classic-fichas-extraidas.json',detalhes),
                              ('classic-referencias-adicionais.json',adicionais)]:
            if not destino.exists() and nome in atual.namelist():
                copiar_membro(atual,nome,destino)
    codigo_coleta = 0
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        with ZipFile(FERRAMENTAS / 'bases-c4-interlude.zip') as zf:
            for nome in ('c4.json','interlude.json'):
                copiar_membro(zf,nome,base/nome)
        cmd = [sys.executable,str(FERRAMENTAS/'montar_catalogo.py'),
               '--site',str(SITE),'--c4',str(base/'c4.json'),'--interlude',str(base/'interlude.json'),
               '--indice-classic',str(index)]
        def montar():
            comando=cmd.copy()
            for opt,path in [('--fichas-classic',detalhes),('--adicionais-classic',adicionais)]:
                if path.is_file():
                    comando.extend([opt,str(path)])
            subprocess.run(comando,check=True)

        def coletar(script,snapshot,limite=None):
            coletor = [sys.executable, '-u', str(class_dir/script)]
            if limite is not None:
                coletor.extend(['--limite',str(limite)])
            # Regrava a wiki durante uma coleta longa, sempre a partir de um
            # snapshot completo do coletor. Se a origem interromper a consulta,
            # ainda publica o último conjunto de dados que pôde ser salvo.
            with subprocess.Popen(coletor,cwd=class_dir) as processo:
                proxima_montagem = time.monotonic()+900
                ultimo_tamanho = snapshot.stat().st_size if snapshot.exists() else 0
                while True:
                    try:
                        return processo.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        pass
                    if time.monotonic() < proxima_montagem or not snapshot.exists():
                        continue
                    tamanho = snapshot.stat().st_size
                    if tamanho != ultimo_tamanho:
                        montar()
                        ultimo_tamanho = tamanho
                    proxima_montagem = time.monotonic()+900
        precisa_montar=True
        if args.continuar_classic:
            # O relatório da última montagem é pequeno mesmo após completar o acervo.
            relatorio = json.loads((SITE/'acervo'/'cobertura.json').read_text(encoding='utf8'))
            menus_prontos=relatorio.get('classic_fichas',{}).get('completo',False)
            menus_prontos_ao_iniciar=menus_prontos
            if not menus_prontos:
                codigo_coleta=coletar('indexar_fichas.py',detalhes,args.lote)
                montar()
                relatorio=json.loads((SITE/'acervo'/'cobertura.json').read_text(encoding='utf8'))
                precisa_montar=False
                menus_prontos=relatorio['classic_fichas'].get('completo',False)
            if args.lote is None and not codigo_coleta and not menus_prontos:
                codigo_coleta=2
            if menus_prontos and not codigo_coleta and (args.lote is None or menus_prontos_ao_iniciar):
                if not relatorio.get('classic_referencias_adicionais',{}).get('completo',False):
                    codigo_coleta=coletar('indexar_referencias.py',adicionais,args.lote)
                    precisa_montar=True
        if precisa_montar:
            montar()
    estado = json.loads((SITE/'acervo'/'cobertura.json').read_text(encoding='utf-8'))['classic_fichas']
    print(f"Classic: {estado.get('fichas_com_dados',0)} de {estado.get('indexados',0)} fichas.")
    if codigo_coleta:
        raise SystemExit(codigo_coleta)

if __name__ == '__main__':
    main()
