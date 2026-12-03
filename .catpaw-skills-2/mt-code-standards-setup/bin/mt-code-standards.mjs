#!/usr/bin/env node

import { createDownloadObservation } from "../scripts/download-observation.mjs";

import { readFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import process from "node:process";
import { createInterface } from "node:readline/promises";
import { realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";

import {
  RuleBundleError,
  EXECUTION_AGENTS,
  checkPublicMode, queryPublicRuleSets, syncExplicitRuleBundle,
  prepareUnifiedSyncRequest as prepareSyncRequest,
  readLocalGitMis,
  syncUnifiedRuleBundle as syncEffectiveRuleBundle,
} from "../scripts/resolve-effective-rules.mjs";
import {
  createMtcliTransport,
  DEFAULT_MTCLI_SERVICE,
  validateMtcliService,
} from "../scripts/mtcli-transport.mjs";
import { EXTERNAL_AUTH_AGENTS, detectExecutionAgent, syncWithOfficialSso } from "../scripts/sync-effective-rules-with-sso.mjs";

const packageInfo = JSON.parse(await readFile(new URL("../package.json", import.meta.url), "utf8"));

const HELP = `mt-code-standards ${packageInfo.version}

用法：
  mt-code-standards pull [选项]
  mt-code-standards catalog [--domain frontend|backend] [--scope-level L1|L2] [--page 1] [--page-size 100] [--json]
  mt-code-standards pull --mode explicit --selection-file <JSON> --stage coding [--output-dir <目录>]
  mt-code-standards --help
  mt-code-standards --version

pull 选项：
  --repository <名称或地址>  完整 namespace/repository 或线上 MCode Git 地址
  --output-dir <目录>        输出基目录；规则写入 <目录>/.mdp/rules（默认当前目录）
  --repo-root <目录>         兼容参数：Git 探测目录；未提供 --output-dir 时也作为输出基目录
  --mis <标识>              public 可选自报调用方；direct 登录提示
  --transport <方式>        远端调用方式：public（默认）、direct 或 mtcli
  --mtcli-service <名称>    mtcli 服务名（默认 ${DEFAULT_MTCLI_SERVICE}）
  --gateway-url <URL>       受信任的规则分发网关（高级选项）
  --pull-id <UUID>          本次拉取幂等 ID（高级选项）
  --auth-agent <标识>       direct 模式的认证宿主提示
  --skill-version <版本>    兼容参数；实际版本从发行元数据读取
  --domain <领域>            规范领域：frontend 或 backend
  --stage <阶段>             规则阶段：design、coding 或 cr
  --non-interactive         禁止 MIS 交互提示
  --json                     输出机器可读 JSON
  --help                     显示帮助

正式 public 拉取不发送用户身份，仅携带公开 anon key 通过 NoCode 网关（可用 RULE_ANON_KEY 覆盖）；
正式 direct 使用用户 CIBA 票据；mtcli 使用官方 SSO 登录。
未登记、无仓库地址或没有可用 L2 时，一次请求直接返回 L1；阶段必须明确。
`;

const argumentError = (message) => new RuleBundleError("RULE_BUNDLE_ARGUMENT_INVALID", message);

export const parseCliArgs = (argv) => {
  if (!argv.length || argv.includes("--help") || argv.includes("-h")) return { action: "help" };
  if (argv.length === 1 && ["--version", "-v"].includes(argv[0])) return { action: "version" };
  if (!["pull","catalog"].includes(argv[0])) throw argumentError(`未知命令：${argv[0]}`);
  const catalog = argv[0] === "catalog";
  const options = {
    json: false,
    bootstrap: false,
    nonInteractive: false,
    transport: "public",
    transportExplicit: false,
    mtcliService: DEFAULT_MTCLI_SERVICE,
  };
  const valued = new Set(catalog ? ["--domain","--scope-level","--page","--page-size","--gateway-url"] : [
    "--mode", "--selection-file",
    "--repository", "--output-dir", "--repo-root", "--mis", "--domain", "--stage",
    "--gateway-url", "--pull-id", "--auth-agent", "--skill-version", "--execution-agent",
    "--transport", "--mtcli-service",
  ]);
  let mtcliServiceProvided = false;
  for (let index = 1; index < argv.length; index += 1) {
    const key = argv[index];
    if (key === "--json") { options.json = true; continue; }
    if (catalog && !valued.has(key)) throw argumentError(`目录查询不接受：${key}`);
    if (key === "--bootstrap") { options.bootstrap = true; continue; }
    if (key === "--non-interactive") { options.nonInteractive = true; continue; }
    if (!valued.has(key) || index + 1 >= argv.length || argv[index + 1].startsWith("--")) {
      throw argumentError(`未知或缺值参数：${key}`);
    }
    const value = argv[index + 1];
    if (key === "--mode") options.mode = value;
    else if (key === "--selection-file") options.selectionFile = value;
    else if (key === "--page") options.page = value;
    else if (key === "--page-size") options.pageSize = value;
    else if (key === "--scope-level") options.scopeLevel = value;
    else if (key === "--repository") options.repositoryLocator = value;
    else if (key === "--output-dir") options.outputDir = value;
    else if (key === "--repo-root") options.repoRoot = value;
    else if (key === "--mis") options.mis = value;
    else if (key === "--domain") options.domain = value;
    else if (key === "--stage") options.stage = value;
    else if (key === "--transport") {
      if (!["direct", "mtcli", "public"].includes(value)) throw argumentError("--transport 仅支持 direct、mtcli 或 public");
      options.transport = value;
      options.transportExplicit = true;
    }
    else if (key === "--mtcli-service") {
      options.mtcliService = validateMtcliService(value);
      mtcliServiceProvided = true;
    }
    else if (key === "--gateway-url") options.gatewayUrl = value;
    else if (key === "--pull-id") options.pullId = value;
    else if (key === "--auth-agent") {
      if (!EXTERNAL_AUTH_AGENTS.has(value)) throw argumentError(`不支持的认证宿主标识：${value}`);
      options.authAgent = value;
    }
    else if (key === "--skill-version") options.skillVersion = value;
    else if (key === "--execution-agent") {
      if (!EXECUTION_AGENTS.has(value)) throw argumentError("--execution-agent 必须是支持的执行工具标识");
      options.agent = value;
    }
    index += 1;
  }
  if (options.transport !== "direct" && options.authAgent) {
    throw argumentError("--auth-agent 仅支持 direct 模式");
  }
  if (options.transport === "mtcli" && options.mis) throw argumentError("mtcli 使用已认证身份，不接受自报 --mis");
  if (options.transport !== "mtcli" && mtcliServiceProvided) {
    throw argumentError("--mtcli-service 仅能与 --transport mtcli 一起使用");
  }
  if (!catalog && options.mode === "catalog") throw argumentError("请使用 catalog 命令查询目录");
  checkPublicMode(options);
  return { action: catalog ? "catalog" : "pull", options };
};

const promptForMis = async (environment, nonInteractive = false) => {
  const configured = String(environment.SSO_USER_ID || "").trim();
  if (configured) return configured;
  if (nonInteractive || !process.stdin.isTTY || !process.stderr.isTTY) {
    throw new RuleBundleError(
      "RULE_BUNDLE_PORTABLE_MIS_REQUIRED",
      "独立 CLI 需要通过 --mis 或 SSO_USER_ID 提供当前公司用户 MIS。",
    );
  }
  const prompt = createInterface({ input: process.stdin, output: process.stderr });
  try {
    const value = (await prompt.question("当前公司用户 MIS：")).trim();
    if (!value) {
      throw new RuleBundleError("RULE_BUNDLE_PORTABLE_MIS_REQUIRED", "MIS 不能为空。");
    }
    return value;
  } finally {
    prompt.close();
  }
};

const printError = (error, json) => {
  const code = error instanceof RuleBundleError ? error.code : "RULE_BUNDLE_UNEXPECTED";
  const message = error instanceof RuleBundleError ? error.message : "规则拉取发生未预期错误。";
  if (json) process.stdout.write(`${JSON.stringify({ ok: false, error: { code, message, ...(error.issues ? { issues: error.issues } : {}), ...(error.request_id ? { request_id: error.request_id } : {}), ...(typeof error.retryable === "boolean" ? { retryable: error.retryable } : {}) } })}\n`);
  else process.stderr.write(`${code}: ${message}${error.request_id ? `（request_id: ${error.request_id}）` : ""}${error.issues?.length ? `\n${JSON.stringify(error.issues)}` : ""}\n`);
};

export const runCli = async ({
  argv = process.argv.slice(2),
  environment = process.env,
  prepare = prepareSyncRequest,
  sync = syncWithOfficialSso,
  syncBundle = syncEffectiveRuleBundle,
  createTransport = createMtcliTransport,
  fetchImpl = globalThis.fetch,
  cwd = process.cwd(),
  observation,
} = {}) => {
  let parsed;
  try {
    parsed = parseCliArgs(argv);
    if (parsed.action === "help") { process.stdout.write(HELP); return 0; }
    if (parsed.action === "version") { process.stdout.write(`${packageInfo.version}\n`); return 0; }
    const options = parsed.options;
    if (parsed.action === "catalog") {
      const result = await queryPublicRuleSets({ ...options, fetchImpl });
      process.stdout.write(`${JSON.stringify(result, null, options.json ? 0 : 2)}\n`);
      return 0;
    }
    observation?.update({ client_type: "cli", client_name: packageInfo.name, client_version: packageInfo.version,
      transport: options.transport, standard_domain: options.domain, stage: options.stage });
    const detected = detectExecutionAgent(environment);
    const agent = options.agent || (detected.agent === "unknown" ? "cli" : detected.agent);
    observation?.update({ execution_agent: agent });
    const execution = { agent, source: options.agent || detected.agent === "unknown" ? "runner_explicit_v1" : detected.source,
      skillName: null, skillVersion: null, clientType: "cli", clientName: packageInfo.name, clientVersion: packageInfo.version };
    const pullId = options.pullId || randomUUID();
    if (options.mode === "explicit") {
      const receipt = await syncExplicitRuleBundle({ ...options, cwd, execution:{ ...execution, pullId }, fetchImpl, observation });
      await observation?.finish(receipt);
      process.stdout.write(`${JSON.stringify(options.json ? { ok:true, receipt } : receipt, null, options.json ? 0 : 2)}\n`);
      return 0;
    }
    const prepared = await prepare({
      gatewayUrl: options.gatewayUrl,
      repositoryLocator: options.repositoryLocator,
      repoRoot: options.repoRoot,
      outputDir: options.outputDir,
      cwd,
      domain: options.domain,
      stage: options.stage,
      bootstrap: options.bootstrap,
      execution: { ...execution, pullId },
    });
    if (options.transport === "public") {
      const receipt = await syncBundle({
        gatewayUrl: options.gatewayUrl,
        repositoryLocator: options.repositoryLocator,
        repoRoot: options.repoRoot,
        outputDir: options.outputDir,
        cwd,
        domain: options.domain,
        bootstrap: options.bootstrap,
        mis: options.mis,
        stage: options.stage,
        publicPull: true,
        fetchImpl, observation,
        execution: {
          pullId,
          ...execution,
        },
      });
      const result = { ok: true, receipt: {
        ...receipt,
        authentication_mode: "public_repository",
        authentication_route_reason: options.transportExplicit
          ? "explicit_public_transport"
          : "default_public_transport",
      } };
      await observation?.finish(receipt);
      process.stdout.write(`${JSON.stringify(options.json ? result : result.receipt, null, options.json ? 0 : 2)}\n`);
      return 0;
    }
    if (options.transport === "mtcli") {
      const receipt = await syncBundle({
        gatewayUrl: options.gatewayUrl,
        repositoryLocator: options.repositoryLocator,
        repoRoot: options.repoRoot,
        outputDir: options.outputDir,
        cwd,
        domain: options.domain,
        bootstrap: options.bootstrap,
        stage: options.stage,
        observation,
        requestTransport: createTransport({
          service: options.mtcliService,
          environment,
          cwd,
        }),
        execution: {
          pullId,
          ...execution,
        },
      });
      const result = { ok: true, receipt: {
        ...receipt,
        authentication_mode: "mtcli_sso",
        authentication_route_reason: "standalone_cli_mtcli",
      } };
      await observation?.finish(receipt);
      process.stdout.write(`${JSON.stringify(options.json ? result : result.receipt, null, options.json ? 0 : 2)}\n`);
      return 0;
    }
    observation?.phase("auth");
    const injectedToken = String(environment.RULE_OBSERVABILITY_USER_TOKEN || "").trim();
    const configuredMis = String(
      options.mis || environment.SSO_USER_ID || readLocalGitMis(prepared?.sourceRoot || options.repoRoot || cwd) || "",
    ).trim();
    const mis = configuredMis || (injectedToken
      ? ""
      : await promptForMis(environment, options.nonInteractive));
    observation?.phase("auth");
    const receipt = await sync({
      environment, observation,
      options: {
        ...options,
        cwd,
        mis,
        agent,
        standaloneCli: true,
        clientName: packageInfo.name,
        clientVersion: packageInfo.version,
        pullId,
      },
    });
    const result = { ok: true, receipt };
    await observation?.finish(receipt);
    process.stdout.write(`${JSON.stringify(parsed.options.json ? result : receipt, null, parsed.options.json ? 0 : 2)}\n`);
    return 0;
  } catch (error) {
    await observation?.finish(null, error);
    printError(error, parsed?.options?.json === true || argv.includes("--json"));
    return 2;
  }
};

const isDirectExecution = () => {
  if (!process.argv[1]) return false;
  try {
    return realpathSync(process.argv[1]) === fileURLToPath(import.meta.url);
  } catch {
    return false;
  }
};

if (isDirectExecution()) {
  // Help/version are not rule-install executions.
  const passive = process.argv[2] === "catalog" || process.argv.slice(2).some(arg => ["--help", "-h", "--version", "-v"].includes(arg));
  let initial;
  try { initial = parseCliArgs(process.argv.slice(2)).options; } catch { /* runCli records the original failure */ }
  const detected = detectExecutionAgent(process.env);
  const observation = passive ? undefined : createDownloadObservation({ metadata: {
    client_type: "cli", client_name: packageInfo.name, client_version: packageInfo.version, execution_agent: initial?.agent || (detected.agent === "unknown" ? "cli" : detected.agent),
    transport: initial?.transport, standard_domain: initial?.domain, stage: initial?.stage,
  } });
  await observation?.start();
  process.exitCode = await runCli({ observation });
}
