# Sistema BR-UTM v4 — Explicação Técnica do Funcionamento

**Destinatário:** Técnico de TI / Analista de Sistemas  
**Sistema:** Gerador de Certidão de Conformidade USS com Assinatura Digital  
**Órgão:** ICEA — Instituto de Controle do Espaço Aéreo  

---

## O que o sistema faz (em uma frase)

O sistema lê o resultado de uma bateria de testes automatizados de um USS (Unmanned Aircraft System Service Supplier — fornecedor de serviços UTM para drones), gera dois documentos oficiais em PDF, assina digitalmente ambos com padrão PAdES e produz um manifesto criptográfico de rastreabilidade.

---

## Contexto: o que é um USS e por que há testes

No sistema BR-UTM, um **USS** é uma empresa ou sistema que oferece serviços de gerenciamento de voo de drones (planejamento, autorização, conformidade). Para operar no espaço aéreo brasileiro, o USS precisa passar por uma **certificação de conformidade** segundo a norma **ASTM F3548-21**.

Os testes são executados pelo **Robot Framework**, que gera um arquivo `output.xml` com o resultado de cada caso de teste (PASS ou FAIL). É esse arquivo que alimenta este sistema.

---

## Visão geral do fluxo

```
output.xml  (Robot Framework)
     │
     ▼
[ETAPA 1] Leitura e análise do XML
     │
     ▼
[ETAPA 2] Geração dos documentos Word (.docx)
     │   ├── Certidão Oficial de Conformidade
     │   └── Relatório Técnico de Avaliação
     │
     ▼
[ETAPA 3] Conversão DOCX → PDF
     │       (via LibreOffice em modo headless)
     │
     ▼
[ETAPA 4] Assinatura Digital PAdES
     │       (padrão europeu de assinatura em PDF)
     │
     ▼
[ETAPA 5] Geração do Manifesto de Rastreabilidade
     │       (JSON assinado com RSA-SHA256)
     │
     ▼
[SAÍDA] 8 arquivos em outputs/
```

---

## Passo a passo detalhado

### Etapa 1 — Leitura e análise do XML (`parse_robot_xml`)

**Arquivo:** `generate_br_utm_certidao_v4.py`

O sistema abre o `output.xml` do Robot Framework e extrai:

| O que extrai | Para que serve |
|---|---|
| Total de testes (pass / fail / skip) | Determinar APROVADO ou REPROVADO |
| Nome de cada teste e seu status | Listar resultados na certidão |
| Tempo de execução de cada teste | Constar no relatório técnico |
| Mensagem de erro dos testes falhos | Evidenciar não-conformidades |
| Nome da suite de testes | Identificar o escopo avaliado |

O critério de decisão é simples: **qualquer falha → REPROVADO**. Somente com zero falhas o resultado é **APROVADO**.

Além disso, o sistema calcula o **SHA-256 do próprio arquivo XML**. Esse hash é a "impressão digital" do resultado dos testes e garante que ninguém alterou o arquivo depois da execução.

---

### Etapa 2 — Geração dos documentos Word (`build_certificate_doc` e `build_technical_report_doc`)

**Arquivo:** `generate_br_utm_certidao_v4.py`

São gerados dois documentos `.docx` distintos:

#### 2a. Certidão Oficial de Conformidade
Documento formal de uma lauda, similar a um diploma. Contém:
- Número único da certidão (ex: `BR-UTM-CERT-20260324-153044`)
- Identificação do USS avaliado (nome, ID, ambiente, escopo)
- Resultado final (APROVADO / REPROVADO) em destaque
- Código público de autenticidade (ex: `BRU-654ACD-F8390A-BFC44A`)
- **QR Code** apontando para a URL de verificação pública
- Hash SHA-256 do XML fonte e do PDF assinado
- Data e hora da emissão

#### 2b. Relatório Técnico de Avaliação
Documento analítico detalhado. Contém:
- Tudo que está na certidão, mais:
- Tabela completa com resultado de **cada teste** (PASS/FAIL/SKIP)
- Tempo de execução de cada teste
- Mensagens de erro dos testes falhos (evidências)
- Estatísticas gerais de execução

Ambos os documentos incluem:
- **Logotipo BR-UTM** gerado programaticamente (PNG)
- **Cabeçalho e rodapé** com número da certidão, código público e paginação automática

---

### Etapa 3 — Conversão DOCX → PDF (`convert_docx_to_pdf`)

**Arquivo:** `generate_br_utm_certidao_v4.py`

O sistema chama o **LibreOffice em modo headless** (sem interface gráfica) para converter os `.docx` em `.pdf`:

```
soffice --headless --convert-to pdf --outdir outputs/ arquivo.docx
```

Isso garante que o layout do documento seja preservado fielmente, sem depender do Microsoft Word.

> **Pré-requisito:** LibreOffice instalado no sistema.  
> **Download:** https://www.libreoffice.org/download/download/

---

### Etapa 4 — Assinatura Digital PAdES (`sign_pdf`)

**Arquivo:** `sign_pdf.py`  
**Biblioteca:** `pyHanko`

Esta é a etapa mais sofisticada. O sistema assina digitalmente os PDFs seguindo o padrão **PAdES** (PDF Advanced Electronic Signatures — padrão europeu, aceito internacionalmente).

#### Como funciona a assinatura:

1. **Certificado X.509:** o sistema usa um par de chaves RSA 2048-bit
   - Em **testes/demonstração:** gera automaticamente um certificado auto-assinado em `certs/`
   - Em **produção:** deve-se substituir pelos arquivos de um certificado **ICP-Brasil**

2. **Modo de assinatura:** `certify=True` — o PDF é certificado (não apenas assinado), o que indica que o documento é o original oficial

3. **Campo de assinatura:** inserido na página 1, canto inferior esquerdo, visível no PDF

4. **Carimbo de tempo (TSA):** opcional — pode ser configurado com a URL da TSA do ITI/ICP-Brasil (`http://timestamp.iti.gov.br`) para provar que o documento existia naquele momento no tempo

5. **Hash final:** após assinar, calcula o SHA-256 do PDF assinado para registro no manifesto

Os dois PDFs assinados são salvos como:
- `output_certidao_ASSINADA.pdf`
- `output_relatorio_tecnico_ASSINADO.pdf`

---

### Etapa 5 — Manifesto de Rastreabilidade (`_build_manifesto` e `_sign_manifesto`)

**Arquivo:** `gerar.py`

O sistema gera um arquivo JSON chamado **manifesto**, que é um registro completo e criptograficamente verificável da execução. Ele contém:

```json
{
  "schema_version": "1.0",
  "execution_uuid": "b398fc30-ad09-4172-8937-cc3cef26fd80",
  "emitido_em": "2026-03-24T15:30:44Z",
  "uss_id": "USS-ICEA-001",
  "uss_nome": "ICEA USS Sandbox",
  "certidao_numero": "BR-UTM-CERT-20260324-153044",
  "codigo_publico_autenticidade": "BRU-654ACD-F8390A-BFC44A",
  "resultado_final": "REPROVADO",
  "verification_url": "https://br-utm.gov.br/certidoes/verificar?...",
  "hashes": {
    "xml_fonte":               "74703b16...",
    "certidao_pdf_assinada":   "d511311a...",
    "relatorio_pdf_assinado":  "a6f011d6..."
  },
  "assinatura_manifesto": {
    "algoritmo": "RSA-PKCS1v15-SHA256",
    "assinatura_hex": "3a7f2c..."
  }
}
```

O manifesto inteiro é então **assinado com RSA-PKCS1v15-SHA256** usando a mesma chave privada dos PDFs. Isso cria uma cadeia de custódia verificável:

```
XML original  →  hash SHA-256  →  consta no manifesto
PDFs assinados  →  hash SHA-256  →  constam no manifesto
Manifesto  →  assinado com RSA  →  qualquer alteração é detectável
```

---

## Arquivos de entrada e saída

### Entrada (obrigatória)

| Arquivo | Descrição |
|---|---|
| `inputs/output.xml` | Resultado dos testes do Robot Framework |

### Saída (gerada em `outputs/`)

| Arquivo | Descrição |
|---|---|
| `output_certidao.docx` | Certidão em Word (editável) |
| `output_certidao.pdf` | Certidão em PDF (sem assinatura) |
| `output_certidao_ASSINADA.pdf` | Certidão em PDF com assinatura digital PAdES ✅ |
| `output_relatorio_tecnico.docx` | Relatório técnico em Word |
| `output_relatorio_tecnico.pdf` | Relatório técnico em PDF (sem assinatura) |
| `output_relatorio_tecnico_ASSINADO.pdf` | Relatório técnico com assinatura digital PAdES ✅ |
| `output_resultado.json` | Metadados completos da execução |
| `manifesto_<uuid>.json` | Manifesto de rastreabilidade assinado ✅ |

---

## Identificadores gerados automaticamente

### Número da Certidão
Formato: `BR-UTM-CERT-AAAAMMDD-HHMMSS`  
Exemplo: `BR-UTM-CERT-20260324-153044`  
Garante unicidade por data/hora UTC.

### Código Público de Autenticidade
Formato: `BRU-XXXXXX-XXXXXX-XXXXXX`  
Exemplo: `BRU-654ACD-F8390A-BFC44A`  
Gerado por SHA-256 do número da certidão + ID do USS + hash do XML. Permite verificar a autenticidade sem expor dados internos.

### UUID de Execução
Exemplo: `b398fc30-ad09-4172-8937-cc3cef26fd80`  
Identificador único por execução, presente em todos os artefatos gerados, permitindo rastrear a origem de qualquer documento.

---

## Como executar

### Demonstração rápida (Windows):
```powershell
# Na pasta do projeto:
.\run_demo.ps1
```

### Execução manual com parâmetros:
```powershell
.venv\Scripts\python.exe gerar.py `
  --xml inputs/output.xml `
  --uss-nome "ECO-UTM USS" `
  --uss-id "USS-BR-001" `
  --ambiente "Produção" `
  --escopo "Planejamento de Voo ASTM F3548-21"
```

### Verificar ambiente antes de executar:
```powershell
py -3.10 setup_check.py
```

---

## Dependências do sistema

| Componente | Versão mínima | Função |
|---|---|---|
| Python | 3.10+ | Linguagem de execução |
| LibreOffice | qualquer | Conversão DOCX → PDF |
| python-docx | 1.1.0+ | Geração dos documentos Word |
| pyHanko | 0.20.0+ | Assinatura digital PAdES |
| cryptography | 41.0.0+ | Geração de certificados X.509 e RSA |
| Pillow | 10.0.0+ | Geração do logotipo e QR code |
| qrcode | 7.4.2+ | Geração do QR code de verificação |
| PyYAML | 6.0+ | Leitura do arquivo de configuração |
| requests | 2.31.0+ | Registro no portal BR-UTM (opcional) |

---

## Diferença entre ambiente de testes e produção

| Aspecto | Testes / Demonstração | Produção |
|---|---|---|
| Certificado | Auto-assinado (gerado na 1ª execução) | Emitido por AC credenciada ICP-Brasil |
| Chave privada | `certs/signing_key.pem` (local) | HSM ou token criptográfico |
| Carimbo de tempo | Não usado | TSA do ITI: `http://timestamp.iti.gov.br` |
| Portal BR-UTM | Não configurado | URL configurada em `config.yaml` |
| Validade legal | Apenas para testes internos | Plena validade jurídica |

---

*Documento gerado em 24/03/2026 — ICEA / BR-UTM*

