---
name: pqc-implementation
description: 'Workflow for adding or migrating to post-quantum cryptography: inventory, protocol choice, hybrid design, integration, testing and rollback. Use for ML-KEM, ML-DSA, SLH-DSA or quantum-safe requests in an application.'
---

# Post-quantum implementation

1. **Inventory** key exchange, signatures, certificates, stored ciphertext and tokens. Record data lifetime, peers and size or latency limits.
2. **Choose the layer.** If TLS carries the data, enabling hybrid key exchange in TLS may be the whole job. Add application-level cryptography only for a need TLS cannot meet.
3. **Check status now** at csrc.nist.gov: FIPS 203, 204 and 205 are final. Look up FN-DSA, HQC and transition dates instead of relying on memory.
4. **Design.** Hybrid X25519 with ML-KEM-768 by default. Combine both secrets through a KDF bound to the protocol, version and transcript. Encrypt with an AEAD. Authenticate the public keys. Give every ciphertext an algorithm id, version and key id.
5. **Integrate a maintained library.** Never hand-write lattice arithmetic. Say whether a FIPS-validated module is required.
6. **Key lifecycle:** generation, storage, rotation, revocation, backup and destruction.
7. **Test:** official known-answer vectors, wrong key, altered and truncated ciphertext, replay, downgrade, old data still readable, handshake size and latency.
8. **Roll out** behind a version flag: read both, write new, re-encrypt, then retire the old. Write the rollback before starting.

Agents: `pqc-research-specialist` leads, `application-security-architect` owns the threat model, `backend-architect` does storage and API changes, and `cybersecurity-researcher` reviews the result.
