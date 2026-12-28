---
tipo: Adicionado
---
- Estrutura de teste para quem contribui: `sh scripts/validar.sh` (recusa certificado, chave ou configuração
  local versionada e roda toda a bateria sem rede), o mesmo no `pre-push` e no CI; testes novos da assinatura
  XMLDSig e do cliente HTTP da Sefin com a rede simulada. Trabalho passa a seguir `branch → develop → main`.
