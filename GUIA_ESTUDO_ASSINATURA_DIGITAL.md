# Guia de Estudo Aprofundado — Assinatura Digital, Segurança e Rastreabilidade
## Aplicação BR-UTM Certidão v4

**Data de elaboração:** 30 de março de 2026  
**Baseado no relatório:** RELATORIO_TECNICO_APP.md v2.0  
**Finalidade:** Material de estudo para compreensão interna e desenvolvimento de novas funcionalidades  

---

## Sumário

1. [Fundamentos de Criptografia Assimétrica (RSA)](#1-fundamentos-de-criptografia-assimétrica-rsa)
2. [Geração da Chave Privada RSA 2048 — Como funciona na prática](#2-geração-da-chave-privada-rsa-2048--como-funciona-na-prática)
3. [Certificado X.509 Auto-assinado](#3-certificado-x509-auto-assinado)
4. [Assinatura de PDF no Padrão PAdES](#4-assinatura-de-pdf-no-padrão-pades)
5. [Hash SHA-256 — O que é e por que é usado](#5-hash-sha-256--o-que-é-e-por-que-é-usado)
6. [UUID v4 — O que é e como funciona](#6-uuid-v4--o-que-é-e-como-funciona)
7. [Manifesto JSON Assinado Criptograficamente](#7-manifesto-json-assinado-criptograficamente)
8. [Carimbo de Tempo RFC 3161 (TSA)](#8-carimbo-de-tempo-rfc-3161-tsa)
9. [Segurança — Proteção de Chaves e Boas Práticas](#9-segurança--proteção-de-chaves-e-boas-práticas)
10. [Mapa Completo das Funções na Aplicação](#10-mapa-completo-das-funções-na-aplicação)
11. [Encadeamento Lógico Completo](#11-encadeamento-lógico-completo)
12. [Como Criar Novas Funcionalidades](#12-como-criar-novas-funcionalidades)

---

## 1. Fundamentos de Criptografia Assimétrica (RSA)

### O que é criptografia assimétrica?

A criptografia assimétrica usa **um par de chaves matematicamente relacionadas**:

- **Chave privada** — mantida em segredo absoluto. Usada para **assinar**.
- **Chave pública** — pode ser distribuída livremente. Usada para **verificar** a assinatura.

A propriedade fundamental é: o que é assinado com a chave privada **só pode ser verificado** com a chave pública correspondente. Não é possível derivar a chave privada a partir da pública (em tempo computacional viável).

### O que é RSA?

RSA (Rivest–Shamir–Adleman) é o algoritmo de criptografia assimétrica mais utilizado no mundo. Baseia-se na dificuldade matemática de fatorar o produto de dois números primos muito grandes.

O tamanho da chave é medido em **bits**:

| Tamanho | Segurança estimada | Uso recomendado |
|---|---|---|
| 1024 bits | Quebrada / insegura | Não usar |
| **2048 bits** | **Segura até ~2030** | **Uso atual (aplicação BR-UTM)** |
| 3072 bits | Segura até ~2040 | Transição recomendada |
| 4096 bits | Muito segura | Alta segurança / longa duração |

A aplicação usa **RSA 2048**, que é o padrão mínimo aceito pelo ICP-Brasil e pela maioria das normas internacionais vigentes.

### Como RSA funciona na assinatura digital?

```
ASSINAR:
  hash(documento) → valor hash
  RSA_Enc(chave_privada, hash) → assinatura digital

VERIFICAR:
  RSA_Dec(chave_pública, assinatura) → hash_recuperado
  hash(documento) == hash_recuperado → VÁLIDA
```

Neste fluxo, o RSA **não cifra o documento inteiro** — ele cifra apenas o hash do documento. Isso é eficiente e seguro.

---

## 2. Geração da Chave Privada RSA 2048 — Como funciona na prática

### Localização no código

**Arquivo:** `sign_pdf.py`  
**Função:** `generate_self_signed_cert(cert_dir, cn, force)`  
**Linhas relevantes:** função completa iniciando na linha 25

### O que acontece passo a passo

#### Passo 1 — Verificar se já existe

```python
key_path = cert_dir / "signing_key.pem"
cert_path = cert_dir / "signing_cert.pem"

if key_path.exists() and cert_path.exists() and not force:
    return key_path, cert_path  # reutiliza sem regenerar
```

A aplicação **não regera** a chave a cada execução. Isso é intencional: regenerar alteraria a identidade criptográfica da aplicação, invalidando verificações anteriores.

#### Passo 2 — Gerar a chave privada RSA 2048

```python
from cryptography.hazmat.primitives.asymmetric import rsa

key = rsa.generate_private_key(
    public_exponent=65537,
    key_size=2048
)
```

- `public_exponent=65537`: expoente público padrão da indústria (valor `0x10001`). É primo e tem apenas dois bits 1 em representação binária, o que torna as operações RSA eficientes.
- `key_size=2048`: tamanho da chave em bits.

A biblioteca `cryptography` usa um gerador de números aleatórios criptograficamente seguro do sistema operacional (`/dev/urandom` no Linux).

#### Passo 3 — Salvar a chave privada em formato PEM

```python
key_path.write_bytes(
    key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    )
)
```

O formato PEM (Privacy Enhanced Mail) é um arquivo texto com a chave codificada em Base64 entre os marcadores:

```
-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEA...
-----END RSA PRIVATE KEY-----
```

**Importante:** `NoEncryption()` significa que a chave **não está protegida por senha**. Em produção com HSM, a chave nunca ficaria em arquivo — estaria protegida pelo hardware.

### O que é o arquivo `certs/signing_key.pem`?

É a **identidade criptográfica** da aplicação. Com ele:
- A aplicação pode **provar** que gerou um documento (assinar).
- Sem ele, não pode assinar nada.
- **Se perdido**, novos documentos terão assinatura diferente dos anteriores.

### Fluxo de localização dos arquivos de certificado

```
Execução de gerar.py
        │
        ├──► args.cert_dir (padrão: "certs/")
        │         │
        │         ▼
        │    sign_pdf.py: generate_self_signed_cert(cert_dir)
        │         │
        │         ├── certs/signing_key.pem  (chave privada RSA 2048)
        │         └── certs/signing_cert.pem (certificado X.509 público)
        │
        └──► _sign_manifesto(manifesto, key_path)
                  │
                  └── certs/signing_key.pem  (mesma chave, reusada)
```

---

## 3. Certificado X.509 Auto-assinado

### O que é um certificado X.509?

Um certificado X.509 é um **documento digital padronizado** (RFC 5280) que associa uma chave pública a uma identidade (nome, organização, país). É o que os navegadores verificam quando você acessa um site HTTPS.

Campos principais de um certificado X.509:

| Campo | Valor na aplicação |
|---|---|
| Common Name (CN) | BR-UTM Autoridade Certificadora de Testes |
| Country (C) | BR |
| Organization (O) | BR-UTM Sistema Certificador |
| Organizational Unit (OU) | Certificação USS |
| Válido de | Data da geração |
| Válido até | 10 anos (3650 dias) |
| Número de série | Aleatório (x509.random_serial_number()) |
| Tipo | CA (BasicConstraints ca=True) |

### O que é "auto-assinado"?

Um certificado **auto-assinado** é aquele em que o `subject` e o `issuer` são **idênticos** — ou seja, o certificado garante sua própria autenticidade sem um terceiro confiável:

```python
subject = issuer = x509.Name([...])  # mesmo nome
cert = x509.CertificateBuilder()
    .subject_name(subject)
    .issuer_name(issuer)   # mesmo que subject = auto-assinado
    .sign(key, hashes.SHA256())  # assina com a própria chave privada
```

Isso é válido para testes, mas **não tem validade jurídica em produção** porque qualquer um pode criar um certificado com qualquer nome. Em produção, o certificado deve ser emitido por uma AC ICP-Brasil que verifica a identidade do requerente.

### Extensões do certificado usadas

```python
# CA=True: este certificado identifica uma autoridade certificadora
x509.BasicConstraints(ca=True, path_length=None)

# KeyUsage: define para que a chave pode ser usada
x509.KeyUsage(
    digital_signature=True,   # pode assinar digitalmente
    content_commitment=True,  # non-repudiation (não-repúdio)
    key_cert_sign=True,       # pode assinar outros certificados (por ser CA)
)
```

---

## 4. Assinatura de PDF no Padrão PAdES

### O que é PAdES?

**PAdES** (PDF Advanced Electronic Signatures) é a norma europeia **ETSI EN 319 102** para assinatura digital de documentos PDF. É o padrão utilizado em:
- ICP-Brasil (infraestrutura de chaves públicas brasileira)
- União Europeia (eIDAS)
- Cartório eletrônico
- Nota fiscal eletrônica PDF

### Por que PAdES e não uma assinatura genérica?

A assinatura PAdES é **embutida dentro do próprio PDF** (ao contrário de uma assinatura destacada em arquivo separado). Isso significa:
- O PDF assinado é um arquivo único e autossuficiente.
- Qualquer leitor PDF compatível pode verificar a assinatura sem ferramentas extras.
- A assinatura cobre o conteúdo do PDF de forma incremental — preserva o documento original.

### Localização no código

**Arquivo:** `sign_pdf.py`  
**Função:** `sign_pdf(pdf_path, signed_path, cert_dir, reason, location, tsa_url)`

### O que acontece passo a passo

#### Passo 1 — Carregar o assinante (chave + certificado)

```python
from pyhanko.sign import signers

signer = signers.SimpleSigner.load(
    key_file=str(key_path),    # certs/signing_key.pem
    cert_file=str(cert_path),  # certs/signing_cert.pem
)
```

`SimpleSigner` é a classe do `pyhanko` que encapsula chave privada + certificado para assinar. Em produção, usaria `PKCS11Signer` para HSM/token.

#### Passo 2 — Configurar o carimbo de tempo (opcional)

```python
from pyhanko.sign.timestamps import HTTPTimeStamper

timestamper = HTTPTimeStamper(tsa_url) if tsa_url else None
```

Se `tsa_url` estiver configurado, o `pyhanko` contacta a TSA durante a assinatura para obter o carimbo de tempo RFC 3161.

#### Passo 3 — Abrir o PDF em modo de escrita incremental

```python
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter

with open(pdf_path, "rb") as inf:
    w = IncrementalPdfFileWriter(inf)
```

O `IncrementalPdfFileWriter` **não reescreve o PDF inteiro** — ele adiciona uma **revisão incremental** ao final do arquivo. Isso preserva o conteúdo original intacto e auditável.

#### Passo 4 — Definir os metadados da assinatura

```python
from pyhanko.sign.signers.pdf_signer import PdfSignatureMetadata

meta = PdfSignatureMetadata(
    field_name="AssinaturaBRUTM",  # nome interno do campo
    reason=reason,                  # motivo da assinatura
    location=location,              # local (Brasil)
    certify=True,                   # tipo Certificação (mais restritivo)
)
```

`certify=True` transforma a assinatura em uma **Assinatura de Certificação** (MDP — Modification Detection and Prevention), que impede que modificações posteriores sejam feitas sem invalidar a assinatura.

#### Passo 5 — Assinar e posicionar o campo visual

```python
from pyhanko.sign import fields as sig_fields

out = signers.sign_pdf(
    w,
    signature_meta=meta,
    signer=signer,
    timestamper=timestamper,
    new_field_spec=sig_fields.SigFieldSpec(
        sig_field_name="AssinaturaBRUTM",
        on_page=0,               # primeira página
        box=(36, 36, 290, 72),   # posição: canto inferior esquerdo
    ),
)
```

A `box` é expressa em **pontos PDF** (1 ponto = 1/72 polegada):
- `(36, 36)` = x=0,5cm, y=0,5cm a partir do canto inferior esquerdo
- `(290, 72)` = largura de ~7cm, altura de ~1cm

#### Passo 6 — Salvar e calcular hash

```python
out.seek(0)
signed_path.write_bytes(out.read())

sha256 = hashlib.sha256(signed_path.read_bytes()).hexdigest()
```

### Resumo visual do fluxo PAdES

```
PDF original (bytes)
        │
        ▼
IncrementalPdfFileWriter (abre em modo append)
        │
        ▼
PdfSignatureMetadata (campo, motivo, local, certify=True)
        │
        ▼
SimpleSigner.sign_pdf()
        │
        ├──► SHA-256 do conteúdo do PDF
        │         │
        │         ▼
        │    RSA_Sign(chave_privada, hash) ──►  assinatura
        │
        ├──► [Opcional] HTTPTimeStamper → TSA RFC 3161
        │         │
        │         ▼
        │    timestamp embutido na assinatura
        │
        ▼
PDF assinado (revisão incremental adicionada ao arquivo)
        │
        ▼
hashlib.sha256(pdf_assinado) → hash SHA-256 registrado
```

---

## 5. Hash SHA-256 — O que é e por que é usado

### O que é uma função hash criptográfica?

Uma função hash transforma **qualquer quantidade de dados** em uma **string de tamanho fixo** (chamada de "digest" ou "resumo"). Para SHA-256:
- Entrada: qualquer sequência de bytes (arquivo, texto, etc.)
- Saída: sempre 256 bits = 64 caracteres hexadecimais

Propriedades fundamentais:
1. **Determinístico:** o mesmo dado sempre produz o mesmo hash.
2. **Avalanche:** qualquer alteração mínima no dado muda completamente o hash.
3. **Irreversível:** não é possível recuperar o dado original a partir do hash.
4. **Resistente a colisão:** praticamente impossível encontrar dois dados diferentes com o mesmo hash.

### Onde o SHA-256 é usado na aplicação

| Uso | Localização | Propósito |
|---|---|---|
| Hash do XML de entrada | `generate_br_utm_certidao_v4.py: sha256_file()` | Prova que o XML não foi alterado |
| Código público de autenticidade | `make_public_code()` | Gera código derivado de certidão + USS + hash XML |
| Hash dos PDFs assinados | `sign_pdf.py: hashlib.sha256()` | Registra identidade do arquivo assinado |
| Assinatura do manifesto | `gerar.py: _sign_manifesto()` | RSA assina sobre o hash SHA-256 do payload |

### Código da função de hash de arquivo

**Arquivo:** `generate_br_utm_certidao_v4.py`

```python
def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
```

Esta função simples lê o arquivo inteiro como bytes e retorna o hash em hexadecimal.

### Código do hash do PDF assinado

**Arquivo:** `sign_pdf.py`

```python
sha256 = hashlib.sha256(signed_path.read_bytes()).hexdigest()
```

---

## 6. UUID v4 — O que é e como funciona

### O que é UUID?

**UUID** (Universally Unique Identifier) é um identificador de 128 bits padronizado pela RFC 4122. Sua representação é:

```
xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
02019e40-fded-470c-ab3f-49145cc759bb
```

São 32 dígitos hexadecimais divididos em 5 grupos.

### UUID v4 — Geração aleatória

Existem várias versões de UUID. A versão 4 é **completamente aleatória** (gerada com CSPRNG — gerador de números aleatórios criptograficamente seguro):

- **128 bits totais**
- **122 bits** são aleatórios (6 bits são reservados para identificar a versão e variante)
- A probabilidade de colisão é astronomicamente baixa: ~1 em 10^18 para um bilhão de UUIDs gerados

O dígito após o terceiro hífen sempre começa com `4` (indica versão 4):  
`02019e40-fded-**4**70c-ab3f-49145cc759bb`

### Onde é gerado na aplicação

**Arquivo:** `gerar.py`  
**Localização:** função `main()`, logo após o parsing dos argumentos CLI

```python
import uuid

execution_uuid = str(uuid.uuid4())
```

Esta **única linha** gera o identificador que rastreia toda a execução. Ela é chamada **uma vez por execução do script** e o valor é propagado para todos os documentos gerados naquela execução.

### Para onde o UUID é propagado

```
gerar.py: execution_uuid = str(uuid.uuid4())
        │
        ├──► create_dual_issue(..., execution_uuid=execution_uuid)
        │         │
        │         ├──► build_certificate_doc(..., execution_uuid=execution_uuid)
        │         │         └──► Campo "UUID da execução" impresso no PDF da certidão
        │         │
        │         ├──► build_technical_report_doc(..., execution_uuid=execution_uuid)
        │         │         └──► Campo "UUID da execução" impresso no PDF do relatório
        │         │
        │         └──► result["execution_uuid"] = execution_uuid
        │                   └──► salvo em output_resultado.json
        │
        ├──► _build_manifesto(execution_uuid, ...)
        │         └──► manifesto["execution_uuid"] = execution_uuid
        │                   └──► salvo em manifesto_<uuid>.json
        │
        └──► manifesto_path = out_dir / f"manifesto_{execution_uuid}.json"
                  └──► nome do arquivo contém o UUID
```

### Por que UUID v4 e não um número sequencial?

| Abordagem | Problema |
|---|---|
| Número sequencial (1, 2, 3...) | Requer banco de dados centralizado; permite enumerar todos os documentos |
| Timestamp puro | Pode colidir em execuções simultâneas; revela informação de quando foi gerado |
| UUID v4 aleatório | Globalmente único sem coordenação central; não-sequencial; não-enumerável |

---

## 7. Manifesto JSON Assinado Criptograficamente

### O que é o manifesto?

O manifesto é um arquivo JSON que funciona como um **"envelope lacrado criptograficamente"** que registra todos os elementos de uma execução. É a prova irrefutável de que:
- O documento foi gerado a partir de um determinado XML (hash XML)
- Os PDFs assinados têm determinados hashes (nenhuma alteração posterior)
- Tudo isso foi produzido numa execução identificada pelo UUID

### Localização no código

**Arquivo:** `gerar.py`  
**Funções:** `_build_manifesto()` e `_sign_manifesto()`

### Como o manifesto é construído — `_build_manifesto()`

```python
def _build_manifesto(execution_uuid: str, result: dict, uss_nome: str, uss_id: str) -> dict:
    return {
        "schema_version": "1.0",
        "execution_uuid": execution_uuid,
        "emitido_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + "Z",
        "uss_id": uss_id,
        "uss_nome": uss_nome,
        "certidao_numero": result["certidao_numero"],
        "codigo_publico_autenticidade": result["codigo_publico_autenticidade"],
        "resultado_final": result["resultado_final"],
        "verification_url": result["verification_url"],
        "hashes": {
            "xml_fonte": result["xml_sha256"],
            "certidao_pdf_assinada": result.get("cert_sha256_assinado"),
            "relatorio_pdf_assinado": result.get("report_sha256_assinado"),
        },
    }
```

### Como o manifesto é assinado — `_sign_manifesto()`

```python
def _sign_manifesto(manifesto: dict, key_path: Path) -> dict:
    # 1. Serializar o payload sem o campo de assinatura
    payload = json.dumps(
        {k: v for k, v in manifesto.items() if k != "assinatura_manifesto"},
        ensure_ascii=False,
        sort_keys=True,    # chaves ordenadas = serialização determinística
    ).encode("utf-8")

    # 2. Carregar a chave privada
    key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)

    # 3. Assinar com RSA-PKCS1v15-SHA256
    sig = key.sign(payload, asym_padding.PKCS1v15(), crypto_hashes.SHA256())

    # 4. Adicionar a assinatura ao manifesto
    manifesto["assinatura_manifesto"] = {
        "algoritmo": "RSA-PKCS1v15-SHA256",
        "assinatura_hex": sig.hex(),
    }
    return manifesto
```

**Por que `sort_keys=True`?** JSON não garante ordem de chaves. Se as chaves ficassem em ordem diferente, a serialização seria diferente, e o hash do payload seria diferente, invalidando a assinatura. Com `sort_keys=True`, a serialização é determinística e reproduzível.

### Algoritmo RSA-PKCS1v15

**PKCS#1 v1.5** é o esquema de preenchimento mais simples para assinatura RSA. O processo interno é:

```
1. hash = SHA256(payload_bytes)
2. padded = PKCS1v15_pad(hash)   # adiciona padding determinístico
3. assinatura = RSA_private_encrypt(padded)
```

Para verificação:
```
1. hash_esperado = SHA256(payload_bytes)
2. hash_verificado = RSA_public_decrypt(assinatura)
3. PKCS1v15_unpad(hash_verificado) == hash_esperado → VÁLIDA
```

---

## 8. Carimbo de Tempo RFC 3161 (TSA)

### O problema que o TSA resolve

Sem carimbo de tempo externo, o único momento registrado na assinatura é o do **relógio local** da máquina que executou o script. Isso é problemático porque:
- O operador poderia ajustar o relógio antes de assinar.
- Não há evidência de terceiro confiável sobre quando o ato ocorreu.

### O que a TSA faz

A **TSA** (Time Stamp Authority) é um servidor confiável que:
1. Recebe o **hash do documento** (nunca o documento em si — preserva privacidade).
2. Emite um **Token de Carimbo de Tempo** (TST) assinado com a chave privada da TSA.
3. O TST contém: o hash recebido + a hora exata (conforme relógio confiável) + a assinatura.

O TST é embutido na assinatura PAdES. Qualquer verificador pode confirmar:
- O documento (pelo hash) existia na data/hora do carimbo.
- A afirmação vem de uma autoridade confiável (TSA).

### Como está implementado

**Arquivo:** `sign_pdf.py`

```python
from pyhanko.sign.timestamps import HTTPTimeStamper

timestamper = HTTPTimeStamper(tsa_url) if tsa_url else None

# ... dentro do sign_pdf():
out = signers.sign_pdf(
    w,
    signature_meta=meta,
    signer=signer,
    timestamper=timestamper,  # se None, sem carimbo; se preenchido, contata TSA
    new_field_spec=...,
)
```

### Configuração

No `config.yaml`:
```yaml
tsa_url: "http://timestamp.iti.gov.br"
```

Ou via CLI:
```bash
python gerar.py --xml inputs/output.xml --tsa-url "http://timestamp.iti.gov.br"
```

A TSA do ITI (Instituto Nacional de Tecnologia da Informação) é gratuita e credenciada ICP-Brasil.

---

## 9. Segurança — Proteção de Chaves e Boas Práticas

### Por que a chave privada não vai para o GitHub?

O arquivo `certs/signing_key.pem` está listado no `.gitignore`, junto com:

```
certs/signing_key.pem
outputs/
inputs/
```

A razão é fundamental: **se a chave privada vazar, qualquer pessoa pode assinar documentos em nome da aplicação**. O histórico Git é permanente — mesmo um commit que posteriormente deletou o arquivo pode ser recuperado. Por isso, a regra é nunca commitar a chave.

O que **é** versionado:
- `certs/signing_cert.pem` (certificado público — pode ser distribuído livremente)

O que **não é** versionado:
- `certs/signing_key.pem` (chave privada — segredo absoluto)

### Por que os inputs e outputs também são ignorados?

Os arquivos em `inputs/` (XMLs de testes) e `outputs/` (PDFs, JSONs gerados) podem conter dados confidenciais dos USS avaliados. São artefatos de execução, não parte do código-fonte.

### Diferença entre uso em testes e produção

| Aspecto | Testes (atual) | Produção (ICP-Brasil) |
|---|---|---|
| Chave privada | Arquivo PEM local sem senha | HSM (Hardware Security Module) ou token A3 |
| Certificado | Auto-assinado | Emitido por AC credenciada ICP-Brasil |
| Validade jurídica | Nenhuma | Plena (MP 2.200-2/2001) |
| Proteção da chave | Sistema de arquivos | Hardware tamper-resistant |
| Portabilidade | Arquivo copiável | Token físico pessoal |

### Como evoluir para produção

Para usar um certificado ICP-Brasil real:
1. Substituir `certs/signing_key.pem` e `certs/signing_cert.pem` pelo certificado emitido pela AC.
2. Se usar token A3/HSM: substituir `SimpleSigner.load()` por `PKCS11Signer` no `sign_pdf.py`.
3. Manter a TSA configurada: `--tsa-url "http://timestamp.iti.gov.br"`.

---

## 10. Mapa Completo das Funções na Aplicação

### Arquivos e suas responsabilidades

| Arquivo | Responsabilidade principal |
|---|---|
| `gerar.py` | Orquestrador principal. UUID, manifesto, portal, CLI. |
| `sign_pdf.py` | Geração de chave/cert + assinatura PAdES. |
| `generate_br_utm_certidao_v4.py` | Parsing XML, geração DOCX, conversão para PDF, hash do XML. |
| `config.yaml` | Valores padrão para USS, ambiente, TSA URL, portal URL. |

### Inventário detalhado de funções por arquivo

#### `gerar.py`

| Função | Linha | O que faz |
|---|---|---|
| `load_config()` | ~38 | Lê `config.yaml` como dict Python |
| `_build_manifesto()` | ~44 | Monta dict do manifesto com UUID, hashes, metadados |
| `_sign_manifesto()` | ~63 | Assina o manifesto com RSA-PKCS1v15-SHA256 |
| `_register_portal()` | ~78 | POST HTTP para registrar manifesto na API do portal |
| `main()` | ~100 | Fluxo completo: args → docs → assina → manifesto → resumo |

#### `sign_pdf.py`

| Função | Linha | O que faz |
|---|---|---|
| `generate_self_signed_cert()` | ~25 | Gera (ou reutiliza) chave RSA 2048 + certificado X.509 |
| `sign_pdf()` | ~100 | Assina PDF com PAdES, retorna SHA-256 do arquivo assinado |

#### `generate_br_utm_certidao_v4.py`

| Função | Linha | O que faz |
|---|---|---|
| `sha256_file()` | ~27 | Hash SHA-256 de qualquer arquivo |
| `now_br()` | ~30 | Data/hora formatada para o Brasil |
| `make_cert_number()` | ~33 | Gera número único de certidão baseado em timestamp |
| `make_public_code()` | ~36 | Cria código público derivado de cert + USS + hash XML |
| `decision_from_summary()` | ~40 | APROVADO se fail==0, senão REPROVADO |
| `parse_robot_xml()` | ~50± | Extrai dados do XML do Robot Framework |
| `build_certificate_doc()` | ~300± | Cria DOCX da certidão com pyhanko |
| `build_technical_report_doc()` | ~450± | Cria DOCX do relatório técnico |
| `convert_docx_to_pdf()` | ~500± | Converte DOCX para PDF via LibreOffice |
| `create_dual_issue()` | ~565 | Orquestra geração dupla (certidão + relatório) |

---

## 11. Encadeamento Lógico Completo

Este é o fluxo completo de uma execução com todos os recursos ativados:

```
INÍCIO: python gerar.py --xml inputs/output.xml \
            --tsa-url "http://timestamp.iti.gov.br" \
            --portal-api-url "https://portal.br-utm.gov.br"

┌─────────────────────────────────────────────────────────────┐
│ ETAPA 0: Inicialização                                      │
│  • load_config() → lê config.yaml                           │
│  • argparse → processa argumentos CLI                       │
│  • execution_uuid = str(uuid.uuid4())  ← UUID GERADO AQUI  │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ ETAPA 1: Geração de documentos [1/4]                        │
│  create_dual_issue(xml_path, ..., execution_uuid)           │
│  │                                                          │
│  ├── parse_robot_xml(xml_path)                              │
│  │     └── sha256_file(xml_path) → xml_sha256              │
│  │                                                          │
│  ├── make_cert_number() → "BR-UTM-CERT-20260330-..."        │
│  ├── make_public_code(cert_number, uss_id, xml_sha256)      │
│  │     └── SHA256(cert_number|uss_id|xml_sha256)            │
│  │                                                          │
│  ├── build_certificate_doc(...)                             │
│  │     └── UUID embutido visivelmente no PDF                │
│  ├── build_technical_report_doc(...)                        │
│  │     └── UUID embutido visivelmente no PDF                │
│  │                                                          │
│  ├── convert_docx_to_pdf(cert_docx, cert_pdf)               │
│  └── convert_docx_to_pdf(report_docx, report_pdf)           │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ ETAPA 2: Assinatura Digital [2/4]                           │
│  sign_pdf(cert_pdf, cert_signed_pdf, cert_dir, tsa_url)     │
│  │                                                          │
│  ├── generate_self_signed_cert(cert_dir)                    │
│  │     ├── [se não existe] rsa.generate_private_key(2048)   │
│  │     │     └── salva em certs/signing_key.pem             │
│  │     └── [se não existe] x509.CertificateBuilder()        │
│  │           └── salva em certs/signing_cert.pem            │
│  │                                                          │
│  ├── SimpleSigner.load(key_file, cert_file)                 │
│  ├── HTTPTimeStamper(tsa_url)  ← acessa TSA para timestamp  │
│  ├── IncrementalPdfFileWriter(pdf)  ← abre PDF para escrita │
│  ├── PdfSignatureMetadata(field_name, reason, certify=True) │
│  ├── signers.sign_pdf(writer, meta, signer, timestamper)    │
│  │     ├── SHA256(conteúdo PDF)                             │
│  │     ├── RSA_Sign(chave_privada, hash)                    │
│  │     └── [se TSA] TST embutido na assinatura              │
│  │                                                          │
│  └── hashlib.sha256(pdf_assinado) → cert_sha256             │
│                                                             │
│  [repete para report_pdf → report_sha256]                   │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ ETAPA 3: Manifesto e Registro [3/4]                         │
│  _build_manifesto(execution_uuid, result, uss_nome, uss_id) │
│  │                                                          │
│  └── manifesto = {                                          │
│        execution_uuid, emitido_em, uss_id, uss_nome,        │
│        certidao_numero, resultado_final,                    │
│        hashes: { xml_fonte, cert_pdf, relatorio_pdf }       │
│      }                                                      │
│                                                             │
│  _sign_manifesto(manifesto, key_path)                       │
│  │                                                          │
│  ├── payload = json.dumps(manifesto, sort_keys=True)        │
│  ├── key = load_pem_private_key(signing_key.pem)            │
│  ├── sig = key.sign(payload, PKCS1v15(), SHA256())          │
│  └── manifesto["assinatura_manifesto"] = { sig.hex() }      │
│                                                             │
│  salva: outputs/manifesto_<uuid>.json                       │
│                                                             │
│  [se portal_api_url]                                        │
│  _register_portal(portal_url, manifesto)                    │
│     └── POST /api/v1/certidoes/registrar                    │
│           └── falha NÃO é crítica (apenas aviso)            │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ ETAPA 4: Resumo [4/4]                                       │
│  Exibe UUID, hashes, caminhos dos arquivos gerados          │
│  Atualiza outputs/output_resultado.json com todos os dados  │
└─────────────────────────────────────────────────────────────┘

ARQUIVOS GERADOS:
├── outputs/output_certidao.pdf
├── outputs/output_certidao_ASSINADA.pdf        ← com PAdES + TSA
├── outputs/output_certidao.docx
├── outputs/output_relatorio_tecnico.pdf
├── outputs/output_relatorio_tecnico_ASSINADO.pdf ← com PAdES + TSA
├── outputs/output_relatorio_tecnico.docx
├── outputs/output_resultado.json               ← UUID, hashes, metadados
└── outputs/manifesto_<uuid>.json               ← manifesto assinado RSA
```

---

## 12. Como Criar Novas Funcionalidades

### Princípios do projeto

Antes de adicionar funcionalidades, entender a arquitetura:

1. **`gerar.py`** é o único ponto de entrada para o usuário — toda nova feature deve ter uma opção CLI aqui.
2. **`sign_pdf.py`** cuida exclusivamente de criptografia de arquivo PDF — mudanças de algoritmo, campo visual ou TSA vão aqui.
3. **`generate_br_utm_certidao_v4.py`** cuida de conteúdo dos documentos — novas seções, campos, tabelas vão aqui.

### Exemplos de novas funcionalidades e onde implementar

#### A) Adicionar novo campo no PDF da certidão

**Arquivo:** `generate_br_utm_certidao_v4.py`  
**Função:** `build_certificate_doc()`  
**Como:** Adicionar nova linha na tabela de metadados passando o valor via parâmetro da função.

```python
# Exemplo: adicionar campo "Versão do Sistema"
def build_certificate_doc(..., versao_sistema: str = ""):
    ...
    campos_meta = [
        ...
        ("Versão do sistema", versao_sistema),
    ]
```

#### B) Assinar com certificado de arquivo externo (não auto-gerado)

**Arquivo:** `sign_pdf.py`  
**Função:** `sign_pdf()`  
**Como:** Aceitar `key_path` e `cert_path` como parâmetros opcionais em vez de usar `generate_self_signed_cert()`.

#### C) Adicionar verificação de assinatura existente

**Arquivo:** `sign_pdf.py` (nova função)  
**Biblioteca:** `pyhanko.sign.validation`

```python
from pyhanko.sign.validation import validate_pdf_signature

def verify_pdf_signature(pdf_path: Path) -> dict:
    """Verifica assinatura(s) em um PDF e retorna resultado."""
    ...
```

#### D) Suporte a múltiplos assinantes

A biblioteca `pyhanko` suporta múltiplas assinaturas incrementais. Seria possível chamar `sign_pdf()` duas vezes no mesmo arquivo: primeira assinatura cria o PDF, segunda adiciona uma revisão incremental adicional com outro signatário.

#### E) Exportar manifesto em formato XML assinado (XMLDSig)

**Arquivo:** `gerar.py` (nova função `_build_manifesto_xml()`)  
**Biblioteca:** `lxml` + `xmlsec`

#### F) Adicionar suporte a PKCS#11 (token físico / HSM)

**Arquivo:** `sign_pdf.py`  
**Como:** Substituir `SimpleSigner.load()` por:

```python
from pyhanko.sign.pkcs11 import PKCS11Signer

signer = PKCS11Signer(
    pkcs11_session=session,  # sessão PyKCS11
    cert_label="meu-certificado",
    token_label="meu-token",
)
```

---

## Referências Técnicas

| Tecnologia | Documentação |
|---|---|
| pyhanko | https://pyhanko.readthedocs.io |
| cryptography (Python) | https://cryptography.io/en/latest/ |
| RFC 4122 (UUID) | https://www.rfc-editor.org/rfc/rfc4122 |
| RFC 3161 (TSA) | https://www.rfc-editor.org/rfc/rfc3161 |
| PAdES (ETSI EN 319 102) | https://www.etsi.org/standards |
| ICP-Brasil | https://www.gov.br/iti/pt-br |
| X.509 (RFC 5280) | https://www.rfc-editor.org/rfc/rfc5280 |
| PKCS#1 v1.5 (RFC 3447) | https://www.rfc-editor.org/rfc/rfc3447 |

---

*Documento gerado para fins de estudo interno da aplicação BR-UTM Certidão v4.*  
*Versão: 1.0 — 30 de março de 2026*
