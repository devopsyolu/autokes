# workflows

`ci.yml` her PR'da ve `main`e her merge'de uygulamayı kurup gerçek bir
videoyla dener. Bağımlılık güncellemesi kurulumu ya da kurguyu bozuyorsa PR
kırmızı olur.

```mermaid
flowchart LR
    PR[PR] --> D[docker: docker compose] --> T[duman testi]
    PR --> Y[yerel: Python 3.12] --> T
    T --> S{geçti mi?}
    S -->|evet| M[merge et]
    S -->|hayır| X[merge etme]
```

## Örnek

`python:3.15-slim` güncellemesinde `onnxruntime` paketi bulunamaz, `docker`
işi derleme adımında durur ve PR kırmızı görünür.

Sonuçları terminalden görmek için: `gh pr checks`

## Dosyalar

| dosya | iş |
|---|---|
| `ci.yml` | shellcheck, kurulum, [birim testleri ve duman testi](../../tests/README.md) |
