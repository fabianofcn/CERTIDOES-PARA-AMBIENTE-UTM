# Relatório Técnico — BR-UTM Certidão v4

**Data:** 23 de março de 2026  
**Repositório:** https://github.com/fabianofcn/br-utm-certidao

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
