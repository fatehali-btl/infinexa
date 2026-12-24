# ADR-002 n8n is never bundled

Accepted. The business question below is **open and belongs to the owner of the product**.

Facts, read on 2026-12-23:

- n8n is under the Sustainable Use License 1.0: use for own internal business, non-commercial or personal purposes. It may be passed on only free of charge for non-commercial purposes (`LICENSE.md` of the package).
- The [licence FAQ](https://github.com/n8n-io/n8n-docs/blob/main/docs/n8n-community-license/license-faq.md) says that a product may not let external end users build or configure their own workflows through it, also not through its API or an AI agent. Such use needs an agreement for embedding.
- Use inside the own organisation is fine.

**Decision.** The product contains no part of n8n, no installer for it and no copied editor. It connects to an n8n that the user runs.

**Consequence.** Inside one organisation all features can be used. **Before giving the business features to customers, ask n8n in
writing** whether this kind of use needs an agreement (license@n8n.io). This is our reading, not legal advice. Without an agreement
the product can be offered with local automations only.
