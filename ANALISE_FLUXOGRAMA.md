# Análise: Diagrama `diagrama-exemplo-brutmlab.drawio` × `generate_br_utm_certidao_v4.py`

**Data da análise:** 06/04/2026

---

## 1. Mapeamento dos Passos do Diagrama

O diagrama está dividido em duas zonas:

| Zona | Descrição |
|------|-----------|
| **BR-UTM Lab** (top) | Geração da certidão e assinatura digital |
| **Zona UTM** (bottom) | Validação/verificação pelo lado do UTM |

---

## 2. Status de Cada Passo

### Zona BR-UTM Lab

| # | Passo no Diagrama | Status | Onde na aplicação |
|---|-------------------|--------|-------------------|
| 1 | **Inputs Usuário** — URL + Token | ⚠️ Parcial | `--verification-base-url` implementado; **Token de autenticação ausente** |
| 2 | **Inputs Usuário** — Versão Software + Nome Empresa + Data Validação | ✅ Feito | `--uss-nome`, `--uss-id`, `--escopo`, `--norma-perfil`, `--ambiente` via argparse |
| 3 | **BR-UTM Lab** (motor central) | ✅ Feito | `create_dual_issue()` — função principal |
| 4 | **output.xml** (entrada do sistema) | ✅ Feito | `--xml` / `parse_robot_xml()` |
| 5 | **Adicionar Metadados Empresa** | ✅ Feito | `build_certificate_doc()` e `build_technical_report_doc()` inserem USS Nome, ID, Ambiente, Escopo, Norma |
| 6 | **output2.xml** (XML com metadados + testes de aceite) | ⚠️ Parcial | Não é gerado um XML enriquecido; os dados são incorporados diretamente no DOCX/PDF |
| 7 | **BD Relatórios** (banco de dados de relatórios) | ❌ Ausente | Apenas JSON local (`--out-json`); **sem persistência em banco de dados** |
| 8 | **Cálculo do Hash** | ✅ Feito | `sha256_file()` calcula SHA-256 do XML; `make_public_code()` gera hash SHA-256 composto |
| 9 | **Hash** (artefato resultado) | ✅ Feito | `xml_sha256` + `codigo_publico_autenticidade` presentes no manifesto e nos documentos |
| 10 | **Gerar Chave** → `key.pem` + `cert.pem` | ❌ Ausente | **Não implementado neste arquivo**; existe `sign_pdf.py` separado mas sem geração de chaves |
| 11 | **Criptografar** (assinar hash com `key.pem`) | ❌ Ausente | O app gera `ready_for_signature=True` mas **não executa a assinatura criptográfica real** |
| 12 | **Assinatura** (artefato final BR-UTM Lab) | ❌ Ausente | Apenas referencia hash do PDF assinado externamente (`--signed-pdf`), sem assinar internamente |

### Zona UTM

| # | Passo no Diagrama | Status | Observação |
|---|-------------------|--------|------------|
| 13 | **Assinatura** (input da Zona UTM) | ❌ Ausente | Nunca gerada automaticamente pela aplicação |
| 14 | **Versão Software + Nome Empresa + Data Validação** (input verificação) | ⚠️ Parcial | Consta nos documentos gerados, mas sem endpoint de verificação ativo |
| 15 | **Checar Informações** (verificar assinatura + dados) | ❌ Ausente | **Não existe endpoint ou rotina de verificação/validação** da certidão emitida |
| 16 | **Valido → Selecionar Area DASA** | ❌ Ausente | Nenhuma integração com DASA implementada |
| 17 | **Inválido → Software Inválido** | ⚠️ Parcial | O campo `resultado_final: REPROVADO` é gerado quando há falhas nos testes, mas não é uma validação na Zona UTM |
| 18 | **BD Relatórios → Checar Informações** | ❌ Ausente | Sem BD, não há consulta possível |

---

## 3. Resumo Visual

```
Diagrama (18 passos)    Implementado    Parcial    Ausente
─────────────────────────────────────────────────────────
Zona BR-UTM Lab (12)        5             3           4
Zona UTM (6)                0             2           4
─────────────────────────────────────────────────────────
TOTAL                       5             5           8
```

---

## 4. Passos Faltantes — Plano de Implementação

### 4.1 Token de Autenticação (Passo 1 — Parcial → Completo)

**O que falta:** receber e validar um token antes de processar.

```
Prioridade: ALTA
Complexidade: Baixa
```

**Passos de implementação:**
1. Adicionar argumento `--token` no `main()` via argparse
2. Criar função `validate_token(token: str, base_url: str) -> bool` que faz `GET base_url/validate?token=...`
3. Chamar `validate_token()` no início de `create_dual_issue()` e abortar com `sys.exit(3)` se inválido
4. Registrar no manifesto JSON: `"token_validated": true/false`

---

### 4.2 output2.xml — XML Enriquecido com Metadados (Passo 6 — Parcial → Completo)

**O que falta:** gerar um XML intermediário com os metadados da empresa integrados ao XML original.

```
Prioridade: MÉDIA
Complexidade: Baixa
```

**Passos de implementação:**
1. Criar função `enrich_xml(xml_path: Path, metadata: dict, output_path: Path) -> Path`
2. Ler o XML original com `xml.etree.ElementTree`
3. Criar um elemento `<company-metadata>` com os campos: `uss_nome`, `uss_id`, `ambiente`, `escopo`, `norma_perfil`, `cert_number`, `generated_at`
4. Inserir como primeiro filho do root element
5. Salvar em `output2.xml` no diretório de saída
6. Calcular SHA-256 do `output2.xml` e registrar no manifesto
7. Adicionar `--output2-xml` como argumento opcional no CLI

---

### 4.3 BD Relatórios — Persistência em Banco de Dados (Passo 7)

**O que falta:** salvar o manifesto da certidão em banco de dados consultável.

```
Prioridade: ALTA
Complexidade: Média
```

**Passos de implementação:**
1. Criar módulo `db_reporter.py` com abstração de banco (SQLite para local, PostgreSQL para produção)
2. Schema da tabela `certidoes`:
   ```sql
   CREATE TABLE certidoes (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       cert_number TEXT UNIQUE NOT NULL,
       public_code TEXT NOT NULL,
       uss_nome TEXT,
       uss_id TEXT,
       resultado TEXT,
       xml_sha256 TEXT,
       pdf_sha256 TEXT,
       verification_url TEXT,
       json_manifest TEXT,
       created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
   );
   ```
3. Criar função `save_to_db(result: dict, db_path: str)` no módulo
4. Adicionar argumento `--db-path` (default: `outputs/relatorios.db`) no CLI
5. Chamar `save_to_db()` ao final de `create_dual_issue()` após gerar o manifesto JSON
6. Criar índice em `cert_number` e `public_code` para consulta rápida

---

### 4.4 Geração de Chaves Criptográficas (Passo 10)

**O que falta:** geração automatizada de `key.pem` (privada) e `cert.pem` (pública).

```
Prioridade: ALTA
Complexidade: Média
```

**Passos de implementação:**
1. Instalar dependência: `cryptography` (já pode estar em requirements.txt)
2. Criar módulo `key_manager.py` com função `generate_key_pair(output_dir: Path, cn: str, org: str, validity_days: int = 365) -> tuple[Path, Path]`
3. Usar `cryptography.hazmat.primitives.asymmetric.rsa` para gerar RSA-4096
4. Gerar certificado X.509 auto-assinado com o CN = `uss_nome`
5. Salvar: `output_dir/key.pem` (privada, permissão 600) e `output_dir/cert.pem` (pública)
6. Adicionar argumento `--gen-keys` (flag) no CLI para acionar geração
7. Adicionar argumento `--key-dir` para especificar diretório onde buscar/salvar as chaves
8. **Segurança:** nunca incluir `key.pem` no manifesto JSON nem nos logs

---

### 4.5 Assinatura Criptográfica Real (Passos 11 e 12)

**O que falta:** assinar o hash do documento com `key.pem` e produzir o artefato de assinatura.

```
Prioridade: ALTA
Complexidade: Alta
```

**Passos de implementação:**
1. Criar função `sign_document(pdf_path: Path, key_path: Path, cert_path: Path) -> dict` em módulo `signer.py`
2. Calcular SHA-256 do PDF: `hashlib.sha256(pdf_path.read_bytes()).hexdigest()`
3. Assinar com RSA-PSS usando a chave privada:
   ```python
   from cryptography.hazmat.primitives import hashes, serialization
   from cryptography.hazmat.primitives.asymmetric import padding
   private_key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
   signature = private_key.sign(pdf_hash_bytes, padding.PSS(...), hashes.SHA256())
   ```
4. Gerar arquivo `<cert_number>.sig` com: assinatura base64 + hash + cert_number + timestamp
5. Gerar arquivo `<cert_number>.sig.json` com toda a cadeia de evidência
6. Integrar chamada a `sign_document()` no final de `create_dual_issue()` após converter PDFs
7. Registrar `signature_file` e `cert_public_key_sha256` no manifesto JSON
8. Opção alternativa: integrar PAdES via `pyhanko` para assinatura embutida no PDF

---

### 4.6 Endpoint de Verificação — Zona UTM (Passos 13–15)

**O que falta:** rotina de verificação que recebe assinatura + dados e valida autenticidade.

```
Prioridade: ALTA
Complexidade: Alta
```

**Passos de implementação:**
1. Criar módulo `verifier.py` com função `verify_certidao(cert_number: str, public_code: str, signature_file: Path, cert_pem: Path) -> dict`
2. Passos internos do verificador:
   a. Consultar BD Relatórios pelo `cert_number` (módulo 4.3)
   b. Recalcular `public_code` e comparar com o armazenado
   c. Carregar assinatura do arquivo `.sig`
   d. Verificar assinatura RSA com `cert.pem` público
   e. Verificar validade temporal (data de validade não expirada)
   f. Retornar `{"valid": True/False, "reason": "...", "certidao": {...}}`
3. Criar script CLI `verify_certidao.py` que chama o verificador
4. Criar endpoint REST `GET /verificar?certidao=<cert_number>&codigo=<public_code>` (Flask/FastAPI) que retorna JSON
5. A URL deste endpoint é exatamente o `verification_url` já gerado no app atual

---

### 4.7 Integração DASA — Seleção de Área (Passo 16)

**O que falta:** ao validar com sucesso, selecionar/notificar a área DASA responsável.

```
Prioridade: MÉDIA
Complexidade: Média (depende da API DASA)
```

**Passos de implementação:**
1. Criar módulo `dasa_integration.py` com função `select_dasa_area(cert_result: dict, dasa_api_url: str, token: str) -> dict`
2. No verificador (4.6), após resultado `valid=True`, chamar `select_dasa_area()`
3. Mapear `escopo` e `norma_perfil` para código de área DASA via tabela de mapeamento configurável
4. Fazer `POST dasa_api_url/areas/select` com payload: `{cert_number, uss_id, area_code, timestamp}`
5. Registrar resposta no BD Relatórios
6. Adicionar argumento `--dasa-api-url` e `--dasa-token` no CLI do verificador

---

## 5. Ordem Sugerida de Implementação

```
Fase 1 — Base Criptográfica (semana 1-2)
  ├── 4.4 Geração de Chaves (key.pem / cert.pem)
  └── 4.5 Assinatura Criptográfica Real

Fase 2 — Persistência (semana 2-3)
  ├── 4.3 BD Relatórios (SQLite local)
  └── 4.2 output2.xml enriquecido

Fase 3 — Verificação (semana 3-4)
  ├── 4.6 Endpoint de Verificação (Zona UTM)
  └── 4.1 Token de Autenticação

Fase 4 — Integração (semana 4-5)
  └── 4.7 Integração DASA
```

---

## 6. Dependências Python a Adicionar

```txt
# requirements.txt — adições necessárias
cryptography>=42.0.0       # Geração de chaves e assinatura
pyhanko>=0.21.0            # Assinatura PAdES em PDF (opcional, alta fidelidade)
flask>=3.0.0               # Endpoint REST de verificação (ou fastapi>=0.110.0)
sqlalchemy>=2.0.0          # Abstração BD Relatórios
requests>=2.31.0           # Token validation + DASA integration
```
