import { confirmedDocumentName, confirmedRuleNumber, PackageContractError } from './package-contract.mjs';

const invalid = (path, message) => { throw new PackageContractError('DRAFT_INVALID', path, message); };
const pair = (match) => match && match[1] + '-' + match[2];
const groupBy = (items, key) => {
  const result = new Map();
  for (const item of items) { const k = key(item); if (k) { if (!result.has(k)) result.set(k, []); result.get(k).push(item); } }
  return result;
};

// Capture only structural declarations in frozen Git bytes. Body references, examples and
// the two-digit document sequence are never evidence of a rule's three-digit number.
function declaredIds(fileUnits) {
  const ids = new Map(), stack = [], metadata = [];
  let fence = null, frontmatter = false, lineNo = 0;
  for (const unit of fileUnits) {
    const seen = new Set();
    for (const line of unit.text.match(/[^\n]+\n?|\n/gu) || []) {
      const raw = line.replace(/[\r\n]+$/u, ''); lineNo++;
      if (lineNo === 1 && raw === '---') { frontmatter = true; continue; }
      if (frontmatter) {
        if (/^(?:---|\.\.\.)\s*$/u.test(raw)) frontmatter = false;
        else {
          const field = /^(?:ruleId|rule_id):\s*["']?([^"\s'#]+)["']?\s*(?:#.*)?$/u.exec(raw);
          if (field) metadata.push(field[1]);
        }
        continue;
      }
      const delim = /^ {0,3}(`{3,}|~{3,})(.*)$/u.exec(raw);
      if (fence) { if (delim && delim[1][0] === fence[0] && delim[1].length >= fence.length && !delim[2].trim()) fence = null; continue; }
      if (delim) { fence = delim[1]; continue; }
      const heading = /^ {0,3}(#{1,6})[ \t]+(.*)$/u.exec(raw);
      if (heading) {
        const depth = heading[1].length;
        while (stack.length && stack.at(-1).depth >= depth) stack.pop();
        const explicit = /^([A-Za-z][A-Za-z0-9_]*-\d+)(?:[ \t]+|$)/u.exec(heading[2])?.[1];
        stack.push({ depth, id: explicit || stack.at(-1)?.id });
      }
      if (raw.trim() && stack.at(-1)?.id) seen.add(stack.at(-1).id);
    }
    ids.set(unit.unit_ref, [...seen]);
  }
  return { ids, metadata };
}

export function bindGitNaming(content, source, units, repairs = []) {
  if (!Array.isArray(repairs)) invalid('/draft/naming_repairs', '命名修改决定必须是列表。');
  const byFile = new Map(source.files.map((file) => [file.source_ref, file])), docs = new Map(content.documents.map((d) => [d.document_ref, d]));
  const rulesByDoc = groupBy(content.rules, (r) => r.document_ref);
  const unitsBySource = groupBy(units, (u) => u.source_ref);
  const declarations = new Map([...unitsBySource].map(([ref, list]) => [ref, declaredIds(list)]));
  const evidence = new Map();
  for (const unit of content.coverage) if (unit.disposition === 'included') {
    const ids = declarations.get(unit.source_ref)?.ids.get(unit.unit_ref) || [];
    for (const ref of Array.isArray(unit.targets) ? unit.targets : []) { if (!evidence.has(ref)) evidence.set(ref, new Set()); for (const id of ids) evidence.get(ref).add(id); }
  }
  const rows = [];
  for (const doc of content.documents) {
    const path = byFile.get(doc.source_ref)?.source_path || '';
    rows.push({ object: doc, ref: doc.document_ref, path, original: path.split('/').at(-1), field: 'confirmed_filename', parse: confirmedDocumentName, label: '文件名' });
  }
  for (const rule of content.rules) {
    const doc = docs.get(rule.document_ref); const file = byFile.get(doc?.source_ref);
    const declared = new Set(evidence.get(rule.rule_ref));
    if (rulesByDoc.get(rule.document_ref)?.length === 1) for (const id of declarations.get(doc?.source_ref)?.metadata || []) declared.add(id);
    rows.push({ object: rule, ref: rule.rule_ref, path: (file?.source_path || '') + ' › ' + rule.title, original: declared.size === 1 ? [...declared][0] : null, observations: [...declared], field: 'confirmed_rule_id', parse: confirmedRuleNumber, label: '规则编号' });
  }
  const rowByRef = new Map(rows.map(r => [r.ref, r])), changes = new Map();
  for (const [index, repair] of repairs.entries()) {
    if (!repair || !['helper_repair', 'platform_conflict'].includes(repair.action) || typeof repair.reason !== 'string' || !repair.reason.trim() || repair.reason.length > 1000 || typeof repair.value !== 'string' || !repair.value.trim() || !rowByRef.has(repair.target_ref) || changes.has(repair.target_ref) || Object.keys(repair).some(k => !['action','target_ref','reason','value'].includes(k))) invalid('/draft/naming_repairs/' + index, '请按具体文档或规则记录用户选择、修订值和原因。');
    changes.set(repair.target_ref, repair);
  }
  const key = (row, value) => { const id = pair(row.parse(value, row.object.category_key)); return id && row.field + ':' + id; };
  const originals = groupBy(rows, r => key(r, r.original));
  const questions = [];
  for (const [index, row] of rows.entries()) {
    if (Object.hasOwn(row.object, row.field)) invalid('/draft/content/' + row.ref + '/' + row.field, '确认名称和编号由固定来源或 naming_repairs 生成，不可直接填写。');
    const repair = changes.get(row.ref);
    if (repair && originals.get(key(row, row.original))?.length === 1 && repair.action !== 'platform_conflict') invalid('/draft/naming_repairs/' + row.ref, row.path + '：原' + row.label + '合规且无冲突，应原样保留。');
    row.value = repair?.value ?? row.original;
    row.problem = row.parse(row.value, row.object.category_key) ? '' : (row.value ? '格式或主分类不符：' + row.value : row.observations?.length ? '原文对应多个编号：' + row.observations.join('、') : '原文缺少明确编号');
    if (repair && !row.problem) content.resolutions.push({ question_ref: 'git_naming_' + index, kind: 'other', affected_refs: [row.ref], decision: row.label + '：' + (row.original ?? '未确定') + ' → ' + repair.value, explanation: repair.reason });
  }
  const finalValues = groupBy(rows, r => key(r, r.value));
  for (const row of rows) {
    const peers = finalValues.get(key(row, row.value)) || [];
    if (peers.length > 1) row.problem = row.value + ' 与 ' + peers.filter(p => p !== row).map(p => p.path).join('、') + ' 的序号重复';
    if (!row.problem) row.object[row.field] = row.value;
    else questions.push({ question_ref: row.ref, message: row.path + '：' + row.label + '，' + row.problem + '。应为 ' + (row.field === 'confirmed_filename' ? (row.object.category_key || '分类') + '-01-topic.md（01–99，小写英文或数字主题，可用连字符）' : (row.object.category_key || '分类') + '-001（001–999）') + '。请选择：修改源文件并重新读取，或授权助手修改整理稿后再预览。' });
  }
  return questions;
}
