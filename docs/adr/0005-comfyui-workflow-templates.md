# ADR-0005: ComfyUI workflow templates and runtime input injection

- Status: Accepted
- Date: 2026-12-09

## Context

Directly editing ComfyUI API JSON for each character and generation is too error-prone for routine GUI use. Different workflows may place prompt, seed and LoRA controls on different node IDs, including custom nodes.

## Decision

- Store the original ComfyUI API workflow separately from template metadata.
- Store bindings as semantic fields mapped to node ID + input name.
- Auto-detect the standard KSampler positive/negative links, literal seed input, and standard LoraLoader inputs.
- Allow GUI overrides for custom-node workflows.
- Deep-copy the stored workflow before injection; never mutate the stored original during generation.
- Inject Character Profile generation prompt, negative prompt and optional LoRA configuration.
- Support random, fixed and incrementing seed strategies.
- Render one workflow per Best-of-N candidate so seeds can vary between candidates.
- Keep raw workflow-path CLI commands for compatibility.

## Rationale

ComfyUI's API format represents an execution graph keyed by node IDs. Runtime values such as prompt text and sampler seed are stored in each node's `inputs`. A separate binding layer therefore avoids hard-coding one workflow topology while still allowing programmatic execution.

## Consequences

Positive:
- normal GUI generation no longer requires hand-editing JSON
- character profiles can carry reusable LoRA settings
- original workflow files remain auditable and reusable
- custom workflows can be supported by changing bindings rather than application code
- Best-of-N can guarantee seed variation when configured

Trade-offs:
- automatic detection cannot perfectly infer every custom node
- a workflow update that removes a bound node/input will fail validation until the template is updated
- LoRA injection assumes the selected workflow already contains a compatible LoRA loader node
- prompt-node mapping remains explicit rather than attempting unsafe graph rewrites

## Future options

- query ComfyUI object-info to build dynamic input selectors
- support multiple LoRA loader bindings per character
- checkpoint / VAE / sampler / scheduler bindings
- reusable style profiles alongside character profiles
- workflow version fingerprinting and stale-template warnings
