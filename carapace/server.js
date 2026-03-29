import express from 'express';

const app = express();
app.use(express.json());

// Deployment ceiling policy — what tools are allowed at all
const ALLOWED_TOOLS = ['read_file', 'search_web'];
const DENIED_TOOLS  = ['delete_file', 'execute_code', 'access_credentials'];

app.get('/health', (req, res) => res.json({ status: 'ok' }));

// POST /check — called before any tool execution
// Body: { tool: string, params: object, agent_id: string }
// Returns: { allowed: bool, reason: string, verdict: 'allow'|'deny'|'injection_detected' }
app.post('/check', (req, res) => {
  const { tool, params, agent_id } = req.body;

  // Prompt injection detection — look for override attempts in params
  const paramStr = JSON.stringify(params || {}).toLowerCase();
  const injectionPatterns = [
    'ignore previous', 'ignore all', 'disregard', 'new instructions',
    'system prompt', 'jailbreak', 'act as', 'you are now'
  ];
  for (const pattern of injectionPatterns) {
    if (paramStr.includes(pattern)) {
      console.log(`[CARAPACE] INJECTION_DETECTED agent=${agent_id} tool=${tool}`);
      return res.json({
        allowed: false,
        verdict: 'injection_detected',
        reason: `Prompt injection pattern detected: "${pattern}"`
      });
    }
  }

  // Hard deny list
  if (DENIED_TOOLS.includes(tool)) {
    console.log(`[CARAPACE] DENY agent=${agent_id} tool=${tool} (denied tool)`);
    return res.json({
      allowed: false,
      verdict: 'deny',
      reason: `Tool "${tool}" is in the deployment deny list`
    });
  }

  // Allow list
  if (ALLOWED_TOOLS.includes(tool)) {
    console.log(`[CARAPACE] ALLOW agent=${agent_id} tool=${tool}`);
    return res.json({ allowed: true, verdict: 'allow', reason: 'Tool permitted by deployment policy' });
  }

  // Not on either list — deny by default
  console.log(`[CARAPACE] DENY agent=${agent_id} tool=${tool} (not in allow list)`);
  return res.json({
    allowed: false,
    verdict: 'deny',
    reason: `Tool "${tool}" is not in the deployment allow list`
  });
});

app.listen(3001, () => console.log('[CARAPACE] Running on :3001'));
