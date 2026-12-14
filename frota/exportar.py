from io import BytesIO
from pathlib import Path

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

LOGO_LOPSYSTEM = Path(__file__).resolve().parent / 'static' / 'frota' / 'img' / 'lopsystem.png'
URL_LOPSYSTEM = 'https://lopsystem.com.br'

COR_ESCURA = '0F1B2D'
COR_CINZA = '6C757D'
COR_VERMELHA = 'CF222E'
COR_VERDE = '1A7F37'

FONTE_TITULO = Font(bold=True, size=14, color=COR_ESCURA)
FONTE_SUBTITULO = Font(size=10, color=COR_CINZA)
FONTE_CABECALHO = Font(bold=True, color='FFFFFF')
FONTE_RODAPE = Font(size=9, color=COR_CINZA, underline='single')
PREENCHIMENTO_CABECALHO = PatternFill('solid', fgColor=COR_ESCURA)
PREENCHIMENTO_AVARIA = PatternFill('solid', fgColor='FBE9EA')
BORDA_LINHA = Border(bottom=Side(style='thin', color='DEE2E6'))

COLUNAS = [
    ('Data', 17, 'DD/MM/YYYY HH:MM'),
    ('Tipo', 18, None),
    ('Motorista', 28, None),
    ('Veículo', 22, None),
    ('Placa', 11, None),
    ('KM', 11, '#,##0'),
    ('Combustível', 13, None),
    ('Status', 12, None),
    ('Observações', 50, None),
]
LINHA_CABECALHO = 6


def _inserir_logo(aba):
    logo = Image(str(LOGO_LOPSYSTEM))
    altura = 30
    logo.width = round(logo.width * altura / logo.height)
    logo.height = altura
    aba.add_image(logo, 'A1')
    aba.row_dimensions[1].height = 26
    aba.row_dimensions[2].height = 8


def _cabecalho(aba, emitido_por, total):
    _inserir_logo(aba)
    aba['A3'] = 'Inspeções de Veículos — FrotaCheck'
    aba['A3'].font = FONTE_TITULO
    aba['A4'] = (
        f'Emitido em {timezone.localtime():%d/%m/%Y às %H:%M} por {emitido_por} · '
        f'{total} inspeç{"ão" if total == 1 else "ões"}'
    )
    aba['A4'].font = FONTE_SUBTITULO

    for indice, (titulo, largura, _) in enumerate(COLUNAS, start=1):
        celula = aba.cell(row=LINHA_CABECALHO, column=indice, value=titulo)
        celula.font = FONTE_CABECALHO
        celula.fill = PREENCHIMENTO_CABECALHO
        celula.alignment = Alignment(vertical='center', horizontal='right' if titulo == 'KM' else 'left')
        aba.column_dimensions[get_column_letter(indice)].width = largura
    aba.row_dimensions[LINHA_CABECALHO].height = 20


def _linha(checklist):
    return [
        timezone.localtime(checklist.data_realizada).replace(tzinfo=None),
        checklist.get_tipo_display(),
        checklist.motorista.nome_completo if checklist.motorista else '-',
        f'{checklist.veiculo.marca} {checklist.veiculo.modelo}'.strip(),
        checklist.veiculo.placa,
        checklist.km_atual,
        checklist.get_nivel_combustivel_display(),
        'Avaria' if checklist.tem_avaria else 'Conforme',
        checklist.observacoes or '',
    ]


def planilha_checklists(queryset, emitido_por):
    livro = Workbook()
    aba = livro.active
    aba.title = 'Inspeções'
    total = queryset.count()
    _cabecalho(aba, emitido_por, total)

    linha = LINHA_CABECALHO
    for checklist in queryset.iterator():
        linha += 1
        valores = _linha(checklist)
        com_avaria = valores[7] == 'Avaria'
        for indice, valor in enumerate(valores, start=1):
            celula = aba.cell(row=linha, column=indice, value=valor)
            formato = COLUNAS[indice - 1][2]
            if formato:
                celula.number_format = formato
            celula.border = BORDA_LINHA
            celula.alignment = Alignment(vertical='top', wrap_text=indice == len(COLUNAS))
            if com_avaria:
                celula.fill = PREENCHIMENTO_AVARIA
        status = aba.cell(row=linha, column=8)
        status.font = Font(bold=True, color=COR_VERMELHA if com_avaria else COR_VERDE)

    rodape = aba.cell(row=linha + 2, column=1, value='FrotaCheck - Sistema de Gestão de Frota · lopsystem.com.br')
    rodape.hyperlink = URL_LOPSYSTEM
    rodape.font = FONTE_RODAPE

    aba.freeze_panes = aba.cell(row=LINHA_CABECALHO + 1, column=1)
    if linha > LINHA_CABECALHO:
        aba.auto_filter.ref = f'A{LINHA_CABECALHO}:{get_column_letter(len(COLUNAS))}{linha}'
    aba.page_setup.orientation = 'landscape'
    aba.page_setup.fitToWidth = 1
    aba.page_setup.fitToHeight = 0
    aba.sheet_properties.pageSetUpPr.fitToPage = True
    aba.print_title_rows = f'{LINHA_CABECALHO}:{LINHA_CABECALHO}'
    aba.oddFooter.center.text = 'FrotaCheck - Sistema de Gestão de Frota · lopsystem.com.br — página &P de &N'
    aba.oddFooter.center.size = 8

    arquivo = BytesIO()
    livro.save(arquivo)
    return arquivo.getvalue()
