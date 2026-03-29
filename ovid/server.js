import express from 'express';
import {
  generateKeypair,
  exportPublicKeyBase64,
  importPublicKeyBase64,
  createOvid,
  verifyOvid
} from '@clawdreyhepburn/ovid';

const app = express();
app.use(express.json());

let rootKeys = null;
let rootPublicKeyB64 = null;

app.get('/health', (req, res) => res.json({ status: 'ok' }));

// POST /init — generate root keypair (call once at startup)
app.post('/init', async (req, res) => {
  rootKeys = await generateKeypair();
  rootPublicKeyB64 = await exportPublicKeyBase64(rootKeys.publicKey);
  res.json({ public_key: rootPublicKeyB64, message: 'Root keypair generated' });
});

// POST /issue — issue an OVID to an agent
app.post('/issue', async (req, res) => {
  if (!rootKeys) return res.status(400).json({ error: 'Not initialized. POST /init first.' });

  const { agent_id, allowed_tools, ttl_seconds = 1800 } = req.body;

  const toolPermissions = (allowed_tools || ['read_file', 'search_web'])
    .map(t => `permit(principal, action == Ovid::Action::"${t}", resource);`)
    .join('\n');

  try {
    const ovid = await createOvid({
      issuerKeys: rootKeys,
      issuer: 'pact-demo-root',
      agentId: agent_id,
      mandate: {
        type: 'agent_mandate',
        rarFormat: 'cedar',
        policySet: toolPermissions,
      },
      ttlSeconds: ttl_seconds,
    });

    console.log(`[OVID] Issued identity to agent=${agent_id}`);
    res.json({
      jwt: ovid.jwt,
      agent_id,
      mandate: ovid.claims.mandate,
      principal: ovid.claims.sub
    });
  } catch (err) {
    console.error('[OVID] Error:', err.message);
    res.status(500).json({ error: err.message });
  }
});

// POST /verify — verify an OVID JWT
app.post('/verify', async (req, res) => {
  if (!rootKeys) return res.status(400).json({ error: 'Not initialized.' });
  try {
    const pubKey = await importPublicKeyBase64(rootPublicKeyB64);
    const result = await verifyOvid(req.body.jwt, pubKey);
    res.json(result);
  } catch (err) {
    res.status(400).json({ valid: false, error: err.message });
  }
});

app.listen(3002, () => console.log('[OVID] Running on :3002'));
