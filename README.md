# BR-UTM v4 — Gerador de Certidão e Relatório Técnico USS

Gera automaticamente **Certidão Oficial de Conformidade USS** e **Relatório Técnico de Avaliação** a partir de arquivos `output.xml` do Robot Framework, com **assinatura digital** embutida nos PDFs (PAdES).

> **Relação com o [br-utm-certifier](https://github.com/fabianofcn/br-utm-certifier):** existe uma reescrita modular deste projeto, organizada como pacote Python com motor de decisão configurável. Os dois repositórios coexistem por ora; avalie qual deles será o sistema de referência para novos desenvolvimentos, para evitar manutenção duplicada.

---

## Estrutura do Projeto

```
br-utm-certidao/
├── generate_br_utm_certidao_v4.py   # Motor gerador (documentos DOCX/PDF)
├── sign_pdf.py                       # Módulo de assinatura digital PAdES
├── gerar.py                          # Wrapper CLI principal
├── config.yaml                       # Configuração padrão editável
├── requirements.txt                  # Dependências Python
├── setup.sh                          # Script de instalação do ambiente
├── run.sh                            # Script de execução rápida
├── inputs/                           # Coloque os arquivos output.xml aqui
├── outputs/                          # PDFs e DOCXs gerados
└── certs/                            # Certificados de assinatura (auto-gerados)
```

---

## Instalação

### Pré-requisitos

- Python 3.10+ 
- LibreOffice (para conversão DOCX → PDF)

### Configurar ambiente

```bash
cd br-utm-certidao
bash setup.sh
```

O script instala o LibreOffice (se ausente), cria o virtualenv `.venv` e instala todas as dependências Python.

---

## Uso

### Execução rápida

```bash
./run.sh inputs/output.xml
```

### Com parâmetros personalizados

```bash
.venv/bin/python gerar.py \
  --xml inputs/output.xml \
  --uss-nome "ECO-UTM USS" \
  --uss-id "USS-BR-001" \
  --ambiente "Produção" \
  --escopo "Planejamento de Voo e Conformidade ASTM"
```

### Pular assinatura digital (só gerar PDFs)

```bash
.venv/bin/python gerar.py --xml inputs/output.xml --sem-assinatura
```

---

## Configuração (config.yaml)

Edite `config.yaml` para definir valores padrão:

```yaml
uss_nome: "ECO-UTM USS Sandbox"
uss_id: "USS-SANDBOX-001"
ambiente: "Sandbox"
escopo: "Planejamento de voo USS"
norma_perfil: "ASTM F3548-21 / Planejamento de voo USS"
verification_base_url: "https://br-utm.gov.br/certidoes"
out_dir: "outputs"
cert_dir: "certs"
```

---

## Arquivos Gerados

Para um XML chamado `output.xml`, são gerados em `outputs/`:

| Arquivo | Descrição |
|---------|-----------|
| `output_certidao.pdf` | Certidão oficial |
| `output_relatorio_tecnico.pdf` | Relatório técnico detalhado |
| `output_certidao_ASSINADA.pdf` | Certidão com assinatura digital PAdES |
| `output_relatorio_tecnico_ASSINADO.pdf` | Relatório com assinatura digital PAdES |
| `output_certidao.docx` | Documento Word da certidão |
| `output_relatorio_tecnico.docx` | Documento Word do relatório |
| `output_resultado.json` | JSON com todos os metadados e hashes SHA-256 |

---

## Assinatura Digital

O módulo `sign_pdf.py` usa **pyhanko** para assinar PDFs em padrão PAdES.

### Ambiente de Testes (padrão)
Um certificado X.509 auto-assinado é gerado automaticamente em `certs/` na primeira execução.

### Ambiente de Produção
Substitua os arquivos gerados pelo certificado ICP-Brasil:
```bash
# Copie seu certificado real:
cp /caminho/para/seu.pem certs/signing_cert.pem
cp /caminho/para/sua_chave.pem certs/signing_key.pem
```

---

## Fluxo de Processamento

```
output.xml (Robot Framework)
    │
    ▼
parse_robot_xml()           ← Extrai testes, estatísticas e metadados
    │
    ▼
build_certificate_doc()     ← Gera certidão oficial (.docx)
build_technical_report_doc()← Gera relatório técnico (.docx)
    │
    ▼
convert_docx_to_pdf()       ← Converte para PDF via LibreOffice
    │
    ▼
sign_pdf()                  ← Assina digitalmente (PAdES) → SHA-256
    │
    ▼
resultado.json              ← Metadados completos com hashes de auditoria
```

---

## Citação

Se este projeto for utilizado em trabalhos, relatórios, pesquisas ou sistemas derivados, cite o repositório no GitHub:

```
Nogueira, Fabiano da Cruz. BR-UTM Certidão v4 — Gerador de Certidão e Relatório
Técnico USS com Assinatura Digital. GitHub, 2026.
Disponível em: https://github.com/fabianofcn/br-utm-certidao
```

BibTeX:
```bibtex
@software{nogueira2026brutmcertidao,
  author  = {Nogueira, Fabiano da Cruz},
  title   = {BR-UTM Certidão v4 — Gerador de Certidão e Relatório Técnico USS com Assinatura Digital},
  year    = {2026},
  publisher = {GitHub},
  url     = {https://github.com/fabianofcn/br-utm-certidao}
}
```

