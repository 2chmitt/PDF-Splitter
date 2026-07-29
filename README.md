# Divisor PDF

Aplicativo desktop em português para Windows que extrai páginas escolhidas e divide PDFs pelo **tamanho real do arquivo salvo**. O processamento ocorre integralmente no computador: nenhum documento, senha ou conteúdo é enviado à internet.

## Funcionalidades

- seleção individual ou em lote, leitura do total de páginas e tamanho original;
- intervalo próprio para cada PDF (`4-1239`, `1-500,700-900`, `1,3,5,10-50` ou `todas`);
- busca binária do maior intervalo que cabe, validado em bytes no disco (`1 MB = 1.000.000 bytes`);
- otimização sem perda com compactação de streams e limpeza de objetos não usados;
- compressão Equilibrada ou Forte somente para uma página isolada que não caiba sem perda;
- gravação por temporário, cancelamento cooperativo, nomes seguros para Windows e relatório textual;
- fila entre a thread de processamento e a thread principal do Tkinter, mantendo a janela responsiva;
- PDFs protegidos por senha (a senha permanece apenas em memória e nunca vai para o log);
- logs rotativos e empacotamento PyInstaller `onedir`, sem console.

## Organização

```text
pdf_splitter/
  app.py
  core/       # intervalos, modelos, compressão e processamento
  gui/        # janela, diálogos e estilos ttk
  utils/      # nomes, validação, relatório e logs
tests/        # testes unitários e PDFs sintéticos temporários
build.bat
pdf_splitter.spec
```

## Requisitos e dependências

- Windows 10/11 e Python 3.12 recomendado (o código aceita Python 3.10+);
- Tkinter, threading e logging vêm com Python;
- [PyMuPDF](https://pymupdf.readthedocs.io/) para PDFs;
- pytest e PyInstaller somente para desenvolvimento/compilação.

### PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pdf_splitter.app
```

Se a política impedir ativação, use diretamente `.\.venv\Scripts\python.exe -m pdf_splitter.app`.

### Prompt de Comando

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements-dev.txt
python -m pdf_splitter.app
```

## Uso

1. Clique em **Adicionar PDF** ou **Adicionar vários PDFs**. Para arquivo protegido, informe a senha solicitada.
2. O intervalo começa como `1-N`. Selecione uma linha e use **Editar intervalo** (ou dê duplo clique).
3. Informe o limite. O padrão de 19 MB deixa margem para portais que anunciam 20 MB.
4. Confira a subpasta `PDFs_divididos`, escolha o modo e as opções.
5. Clique em **Processar**. **Cancelar** interrompe antes da próxima gravação/teste seguro e preserva partes prontas.

Entradas vazias, intervalos invertidos, página zero, caracteres inválidos e páginas inexistentes produzem uma mensagem clara. Repetições são removidas e o resultado é ordenado. Blocos separados, como `1-500,700-900`, são processados separadamente: uma parte **nunca atravessa a lacuna**, portanto nenhuma página não selecionada é incluída.

## Modos de processamento

| Modo | Comportamento |
|---|---|
| Otimização sem perda (padrão) | Preserva aparência e texto pesquisável. Uma página isolada acima do limite gera aviso, não arquivo inválido. |
| Compressão equilibrada | Se necessário, tenta somente a página isolada em 180/165/150 DPI e JPEG 82/78/75. |
| Compressão forte | Se necessário, tenta somente a página isolada em 130/115/100 DPI e JPEG 68/62/55. |

A rasterização pode perder texto pesquisável; esta versão **não implementa OCR**. Para proibir rasterização automática, mantenha **Otimização sem perda**. Os parâmetros ficam centralizados em `core/compression.py` para evolução futura.

## Como a garantia de tamanho funciona

Para cada bloco consecutivo, o programa cria candidatos numa pasta temporária e mede o tamanho efetivamente salvo. Uma busca binária encontra a maior sequência dentro do limite. A parte definitiva é reconstruída com a mesma configuração, medida novamente e só então publicada. Temporários são eliminados mesmo em erro. O original é apenas lido e nunca alterado.

Links e anotações compatíveis são copiados pelo PyMuPDF. A manutenção integral de marcadores hierárquicos em partes recortadas não é garantida. A opção de otimização permanece habilitada na primeira versão porque todo candidato precisa ser reconstruído para medição; desmarcá-la reserva a preferência para evolução futura.

## Testes

```powershell
python -m pytest
```

Os testes criam PDFs sintéticos em diretórios temporários; nenhum documento real integra o repositório. Cobrem intervalos, nomes, decimais, uma/múltiplas partes, limite mínimo, página isolada, cancelamento, falha de salvamento, pasta sem escrita e garantia do limite.

## Gerar o executável

No Prompt de Comando ou PowerShell:

```bat
build.bat
```

O script cria `.venv`, instala dependências, limpa builds, executa testes e usa o arquivo spec. Resultado:

```text
dist\DivisorPDF\DivisorPDF.exe
```

O formato `onedir` é o padrão por ser mais previsível com bibliotecas nativas. Para experimentar `onefile` (inicialização mais lenta e não recomendado como distribuição principal):

```bat
.venv\Scripts\python -m PyInstaller --noconfirm --clean --onefile --windowed --name DivisorPDF pdf_splitter\app.py
```

## Logs, privacidade e solução de problemas

Logs ficam em `%LOCALAPPDATA%\DivisorPDF\logs\divisor_pdf.log`, com rotação de três backups. Não contêm senhas nem conteúdo dos PDFs.

- **PDF não abre:** confirme que não está corrompido e tente a senha novamente.
- **Parte isolada não cabe:** selecione Equilibrada/Forte ou aumente o limite; redução não é matematicamente garantida para limites extremos.
- **Sem permissão:** escolha uma pasta do usuário, como Documentos. Unidades de rede podem não oferecer a mesma atomicidade de disco local.
- **Antivírus alerta no `.exe`:** gere localmente com `build.bat`; executáveis PyInstaller sem assinatura podem exigir liberação administrativa.
- **Janela não abre no Linux:** instale o pacote Tk da distribuição. O produto de destino e o build suportado são Windows.

## Limitações conhecidas

- não há OCR nem preservação de texto após rasterização;
- marcadores de documento podem não ser mantidos/recalculados em arquivos recortados;
- arrastar e soltar exigiria uma dependência externa e foi deliberadamente omitido para estabilidade;
- os PDFs do lote são processados sequencialmente; isso reduz consumo de memória;
- a rasterização é limitada a três tentativas predefinidas, impedindo loops infinitos;
- permissões DRM e o direito de processar o documento continuam sob responsabilidade do usuário.

## Segurança

Não existem clientes HTTP, telemetria, APIs, nuvem ou upload. O aplicativo trabalha somente com caminhos locais escolhidos pelo usuário. Arquivos originais jamais são sobrescritos; a opção **Sobrescrever existentes** aplica-se apenas a partes de saída com o mesmo nome.
