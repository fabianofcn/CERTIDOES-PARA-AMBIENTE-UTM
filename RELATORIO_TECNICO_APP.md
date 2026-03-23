# Relatório Técnico — BR-UTM Certidão v4

**Data:** 23 de março de 2026  
**Repositório:** https://github.com/fabianofcn/br-utm-certidao  
**Versão do documento:** 2.0 — inclui melhorias de rastreabilidade e registro no portal

---

## 1. Visão Geral

A aplicação **BR-UTM Certidão v4** processa resultados de testes automatizados do Robot Framework e gera documentos oficiais de conformidade (certidão e relatório técnico) com assinatura digital.

---

## 2. Entrada: Arquivo XML

### 2.1 Como passar o arquivo

O caminho do XML é informado obrigatoriamente via argumento CLI:

```bash
python gerar.py --xml inputs/output.xml
```

Não há suporte a definição do caminho via `config.yaml`. Se o argumento não for informado, o programa encerra com erro:

```
gerar.py: error: the following arguments are required: --xml
```

### 2.2 Formato esperado

A aplicação **não aceita qualquer XML genérico** — ela espera especificamente um arquivo gerado pelo **Robot Framework v5+** (`schemaversion="5"`).

Estrutura mínima obrigatória:

```xml
<robot generator="Robot 7.x" generated="YYYY-MM-DDTHH:MM:SS" schemaversion="5">
  <statistics>
    <total>
      <stat pass="N" fail="N" skip="N"/>
    </total>
  </statistics>
  <suite name="...">
    <test id="..." name="...">
      <status status="PASS|FAIL|SKIP" start="..." elapsed="..."/>
      <doc>...</doc>
    </test>
  </suite>
</robot>
```

Para verificar a versão do schema do XML:

```bash
head -3 seu_output.xml
# Deve conter: schemaversion="5"
```

### 2.3 Campos extraídos do XML

| Campo | Tag XML |
|---|---|
| Totais pass/fail/skip | `./statistics/total/stat` |
| Metadados do executor | `root/@generator`, `root/@generated` |
| Nome da suíte | `./suite[@name]` |
| Testes individuais | `.//test[@id|@name]` |
| Status e tempo de execução | `.//status[@status|@elapsed|@start]` |
| Mensagens de erro | `./status[text]` |
| Documentação dos testes | `./doc[text]` |

### 2.4 Validação

Não há validação formal de schema (XSD/DTD). O parser usa `xml.etree.ElementTree` do Python com `attrib.get()` e valores padrão — se um campo não for encontrado, retorna `0` ou string vazia silenciosamente.

### 2.5 Compatibilidade com outros XMLs do Robot Framework

Sim — qualquer XML gerado pelo Robot Framework com `schemaversion="5"` será processado normalmente. Os dados de resultado (testes, status, tempos) mudam conforme o XML passado. Os dados da certidão (nome do USS, ambiente, norma) continuam vindo do `config.yaml` e argumentos CLI.

---

## 3. Assinatura Digital e Hash

### 3.1 Geração da chave privada (RSA 2048)

Na primeira execução, a aplicação gera automaticamente:

- `certs/signing_key.pem` — chave privada RSA 2048 bits
- `certs/signing_cert.pem` — certificado X.509 auto-assinado, validade 10 anos

Se os arquivos já existirem, são reutilizados (sem regeneração).

### 3.2 Assinatura do PDF (padrão PAdES)

A biblioteca `pyhanko` é utilizada para assinar os PDFs no padrão **PAdES** (PDF Advanced Electronic Signatures). O campo de assinatura é inserido visualmente na primeira página (canto inferior esquerdo, posição `box=(36, 36, 290, 72)`).

Parâmetros da assinatura:
- **Algoritmo:** SHA-256 com RSA 2048
- **Campo:** `AssinaturaBRUTM`
- **Tipo:** Certificação (`certify=True`)
- **Motivo padrão:** "Assinatura digital institucional BR-UTM"
- **Local padrão:** Brasil

### 3.3 Hash do arquivo assinado

Após a assinatura, é calculado o **SHA-256** do PDF assinado via `hashlib.sha256()`. Esse hash é:
- Exibido no terminal durante a execução
- Armazenado no `outputs/output_resultado.json`

### 3.4 Fluxo completo de assinatura

```
PDF gerado (certidão ou relatório)
        ↓
certs/signing_key.pem (RSA 2048)
        ↓
Assinatura PAdES com SHA-256 (pyhanko)
        ↓
PDF assinado (_ASSINADA.pdf / _ASSINADO.pdf)
        ↓
hashlib.sha256() → hash final registrado
```

### 3.5 Observação para produção

O certificado atual é **auto-assinado** e destinado apenas a testes. Para uso em produção com validade jurídica, os arquivos `certs/signing_key.pem` e `certs/signing_cert.pem` devem ser substituídos por um certificado emitido por uma **Autoridade Certificadora credenciada ICP-Brasil** (via token HSM ou A3/A1).

---

## 4. Saídas Geradas

| Arquivo | Descrição |
|---|---|
| `outputs/output_certidao.pdf` | Certidão de conformidade (sem assinatura) |
| `outputs/output_certidao_ASSINADA.pdf` | Certidão com assinatura digital PAdES |
| `outputs/output_certidao.docx` | Certidão em formato Word |
| `outputs/output_relatorio_tecnico.pdf` | Relatório técnico (sem assinatura) |
| `outputs/output_relatorio_tecnico_ASSINADO.pdf` | Relatório técnico com assinatura digital |
| `outputs/output_relatorio_tecnico.docx` | Relatório técnico em formato Word |
| `outputs/output_resultado.json` | JSON com metadados, hashes e resultado geral |

---

## 5. Segurança

- A chave privada (`signing_key.pem`) está protegida pelo `.gitignore` e **nunca é enviada ao repositório GitHub**
- Somente o certificado público (`signing_cert.pem`) é versionado
- Os arquivos de saída (`outputs/`) e de entrada (`inputs/`) também são ignorados pelo `.gitignore`

---

## 6. Rastreabilidade e Integridade — Melhorias Implementadas

### 6.1 UUID por execução

Cada execução gera um **UUID v4** único que identifica aquela emissão de forma global e irrefutável.

- Gerado automaticamente com `uuid.uuid4()` a cada chamada de `gerar.py`
- Embutido visualmente como campo nos PDFs da certidão e do relatório técnico
- Presente no JSON de resultado (`output_resultado.json`) e no manifesto
- Serve como chave de busca no portal para cruzar o documento depositado com o registro original

**Exemplo:**
```
UUID da execução: 02019e40-fded-470c-ab3f-49145cc759bb
```

---

### 6.2 Manifesto JSON assinado criptograficamente

Após gerar e assinar os PDFs, a aplicação produz um arquivo `manifesto_<uuid>.json` em `outputs/` contendo:

| Campo | Descrição |
|---|---|
| `execution_uuid` | UUID único da execução |
| `emitido_em` | Timestamp UTC de emissão |
| `uss_id` / `uss_nome` | Identificação do USS avaliado |
| `certidao_numero` | Número da certidão |
| `codigo_publico_autenticidade` | Código público de verificação |
| `resultado_final` | APROVADO ou REPROVADO |
| `verification_url` | URL pública de verificação |
| `hashes.xml_fonte` | SHA-256 do arquivo XML de entrada |
| `hashes.certidao_pdf_assinada` | SHA-256 da certidão PDF assinada |
| `hashes.relatorio_pdf_assinado` | SHA-256 do relatório PDF assinado |
| `assinatura_manifesto` | Assinatura RSA-PKCS1v15-SHA256 do payload |

**Exemplo de manifesto:**
```json
{
  "schema_version": "1.0",
  "execution_uuid": "02019e40-fded-470c-ab3f-49145cc759bb",
  "emitido_em": "2026-03-23T17:52:16Z",
  "uss_id": "USS-SANDBOX-001",
  "certidao_numero": "BR-UTM-CERT-20260323-175213",
  "resultado_final": "REPROVADO",
  "hashes": {
    "xml_fonte": "74703b16a2c0e1e739640b29e385eb76fc98c165d32efff44e22432b740251da",
    "certidao_pdf_assinada": "cfb482026c23798175a9acb0482bd1e53730b35e36e25aa0ddc10881c84ed2d2",
    "relatorio_pdf_assinado": "aeeed8db384b4eca0d3985b059e4b5e96b2c38d7dbfd9e7320660a72c3a7821a"
  },
  "assinatura_manifesto": {
    "algoritmo": "RSA-PKCS1v15-SHA256",
    "assinatura_hex": "00377ff8e0a2417d..."
  }
}
```

O payload do manifesto (sem o campo `assinatura_manifesto`) é serializado em JSON com chaves ordenadas e assinado com a **chave privada RSA 2048 local**. O portal pode verificar a autenticidade com o certificado público.

---

### 6.3 Carimbo de tempo — TSA RFC 3161

A assinatura PAdES dos PDFs agora suporta **carimbo de tempo externo (timestamp)** conforme o padrão **RFC 3161**, provido por uma Autoridade de Carimbo de Tempo (TSA).

**Por que é importante?**  
Sem TSA, o provedor poderia alegar que o documento foi gerado antes ou depois da data real. O carimbo de tempo emitido por uma entidade confiável ancora o documento a um instante verificável e irrefutável.

**Configuração:**

No `config.yaml`:
```yaml
tsa_url: "http://timestamp.iti.gov.br"
```

Ou via CLI:
```bash
python gerar.py --xml inputs/output.xml --tsa-url "http://timestamp.iti.gov.br"
```

**TSA recomendada (gratuita):** ITI/ICP-Brasil — `http://timestamp.iti.gov.br`

O timestamp é embutido na assinatura PAdES do PDF pela biblioteca `pyhanko` via `HTTPTimeStamper`. Quando `tsa_url` está vazio, a assinatura é gerada sem timestamp (aceitável em ambiente de testes).

---

### 6.4 Hook de registro na API do portal BR-UTM

Imediatamente após gerar o manifesto, a aplicação pode registrar automaticamente os dados na API do portal BR-UTM. Esse registro **ancora os hashes no portal antes de o pacote ser entregue ao provedor**, tornando qualquer adulteração posterior detectável.

**Endpoint chamado:**
```
POST <portal_api_url>/api/v1/certidoes/registrar
Content-Type: application/json

{ ...conteúdo completo do manifesto... }
```

**Configuração:**

No `config.yaml`:
```yaml
portal_api_url: "https://portal.br-utm.gov.br"
```

Ou via CLI:
```bash
python gerar.py --xml inputs/output.xml --portal-api-url "https://portal.br-utm.gov.br"
```

**Comportamento:** A falha no registro (portal indisponível, timeout etc.) é **não crítica** — a aplicação exibe aviso e continua normalmente, gerando todos os arquivos localmente. O operador pode registrar manualmente mais tarde usando o manifesto salvo em `outputs/`.

---

### 6.5 Fluxo completo com as melhorias

```
BR-UTM LAB
───────────────────────────────────────────────────
1. Robot Framework executa testes
   └─ output.xml gerado

2. python gerar.py --xml output.xml \
       --tsa-url "http://timestamp.iti.gov.br" \
       --portal-api-url "https://portal.br-utm.gov.br"

   [1/4] Gera certidão.pdf + relatorio.pdf (com UUID embutido)
   [2/4] Assina PDFs com PAdES + TSA RFC 3161
   [3/4] Gera manifesto_<uuid>.json assinado RSA
         └─ POST automático para API do portal (ancora hashes)
   [4/4] Resumo com UUID, hashes e caminhos

Pacote entregue ao provedor USS:
├── certidao_ASSINADA.pdf
├── relatorio_tecnico_ASSINADO.pdf
└── manifesto_<uuid>.json

Portal BR-UTM (verificação na entrega):
├── Busca UUID no banco de dados
├── Compara hashes do manifesto depositado com o registrado
├── Valida assinatura PAdES dos PDFs
└── Valida assinatura RSA do manifesto
```

---

### 6.6 Saídas geradas (atualizado)

| Arquivo | Descrição |
|---|---|
| `outputs/output_certidao.pdf` | Certidão (sem assinatura) |
| `outputs/output_certidao_ASSINADA.pdf` | Certidão com PAdES + TSA |
| `outputs/output_certidao.docx` | Certidão em Word |
| `outputs/output_relatorio_tecnico.pdf` | Relatório técnico (sem assinatura) |
| `outputs/output_relatorio_tecnico_ASSINADO.pdf` | Relatório com PAdES + TSA |
| `outputs/output_relatorio_tecnico.docx` | Relatório em Word |
| `outputs/output_resultado.json` | JSON com UUID, hashes, certidão nº e resultado |
| `outputs/manifesto_<uuid>.json` | Manifesto assinado com todos os hashes da execução |

---

### 6.7 Uso em produção

```bash
python gerar.py \
  --xml inputs/output.xml \
  --uss-nome "Minha USS Ltda." \
  --uss-id "USS-001" \
  --tsa-url "http://timestamp.iti.gov.br" \
  --portal-api-url "https://portal.br-utm.gov.br"
```

Para desativar o registro no portal (operação local apenas):
```bash
python gerar.py --xml inputs/output.xml --tsa-url "http://timestamp.iti.gov.br"
```

Para pular assinatura (apenas geração de documentos, em desenvolvimento):
```bash
python gerar.py --xml inputs/output.xml --sem-assinatura
```

