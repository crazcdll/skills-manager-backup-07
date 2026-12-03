import test from 'node:test';
import assert from 'node:assert/strict';
import { bindGitNaming } from './git-naming.mjs';
import { confirmedDocumentName, confirmedRuleNumber } from './package-contract.mjs';

function bind(entries, repairs) {
  const documents = [], rules = [], coverage = [], files = [], units = [];
  for (const [i,[path,text]] of entries.entries()) {
    const document_ref = 'doc_' + i, source_ref = 'src_' + i, rule_ref = 'rule_' + i, unit_ref = 'unit_' + i;
    files.push({source_ref,source_path:path}); units.push({source_ref,unit_ref,text});
    documents.push({document_ref,source_ref,category_key:'DB'});
    rules.push({document_ref,rule_ref,title:'逻辑规则 ' + (i+1),category_key:'DB'});
    coverage.push({source_ref,unit_ref,targets:[rule_ref],disposition:'included'});
  }
  const content = {documents,rules,coverage,resolutions:[]};
  const questions = bindGitNaming(content,{files},units,repairs);
  return {content,questions};
}
const fix = (target_ref,value) => ({target_ref,value,reason:'合成测试：用户选择修订此项。',action:'helper_repair'});

test('scope: retain explicit numbers only; do not infer one from filename, examples or text', () => {
  const result = bind([['sub/DB-07-index.md','# 规则 DB-899\n~~~md\n### DB-002 示例伪标题\n~~~\n参考 DB-945。']]);
  assert.equal(result.content.documents[0].confirmed_filename,'DB-07-index.md');
  assert.equal(result.content.rules[0].confirmed_rule_id, undefined);
  assert.equal(result.questions.length,1);
  assert.match(result.questions[0].message,/sub\/DB-07-index.md.*逻辑规则 1.*缺少明确编号.*重新读取.*授权/u);
  const {content,questions} = bind([['DB-07-index.md','---\nruleId: "DB-209"\n---\n# 索引检查\n保留查询条件。']]);
  assert.equal(questions.length,0); assert.equal(content.rules[0].confirmed_rule_id,'DB-209');
  const conflict = bind([['DB-07-index.md','---\nrule_id: DB-210\n---\n## DB-209 索引检查\n保留查询条件。']]);
  assert.match(conflict.questions[0].message,/多个编号/u);
});
test('duplicate document slots and rule numbers list both sources; repair one side and recheck', () => {
  const entries = [['a/DB-01-index.md','## DB-008 优化查询'],['b/DB-01-schema.md','## DB-008 检查字段']];
  const blocked = bind(entries);
  assert.equal(blocked.questions.length,4);
  assert.ok(blocked.questions.every(({message}) => message.includes('a/DB-01-index.md') && message.includes('b/DB-01-schema.md') && message.includes('重复')));
  const partial = bind(entries,[fix('doc_1','DB-02-schema.md')]);
  assert.deepEqual(partial.questions.map(q => q.question_ref), ['rule_0','rule_1']);
  const {content,questions} = bind(entries,[fix('doc_1','DB-02-schema.md'),fix('rule_1','DB-207')]);
  assert.deepEqual(questions,[]); assert.deepEqual(content.rules.map(r=>r.confirmed_rule_id),['DB-008','DB-207']);
  assert.deepEqual(content.documents.map(d=>d.confirmed_filename),['DB-01-index.md','DB-02-schema.md']);
});
test('valid identities cannot silently change, and invalid ones require a targeted valid repair', () => {
  const src = [['DB-07-index.md','## DB-801 索引检查']];
  assert.throws(()=>bind(src,[fix('doc_0','DB-08-index.md')]),/应原样保留/u);
  assert.throws(()=>bind(src,[fix('rule_0','DB-802')]),/应原样保留/u);
  assert.throws(()=>bind(src,[{...fix('rule_0','DB-802'),action:'auto'}]),/用户选择/u);
  const wrong = bind([['规则.md','## DB-00 检查']], [fix('doc_0','DB-01-索引.md')]);
  assert.equal(wrong.questions.length,2);
  assert.match(wrong.questions[1].message,/DB-00/u);
  const fixed = bind([['DB-07-query.md','## DB-205 规则']], [{...fix('rule_0','DB-207'),action:'platform_conflict',reason:'平台提示 DB-205 已被使用，用户授权此更改。'}]);
  assert.deepEqual(fixed.questions,[]); assert.equal(fixed.content.rules[0].confirmed_rule_id,'DB-207');
});
test('platform width, positive ranges, category, kebab topic length and tokens are enforced', () => {
  assert.ok(confirmedDocumentName('DB-99-'+ 'a'.repeat(120) +'.md','DB'));
  for (const name of ['DB-00-file.md','DB-100-file.md','DB-01-file-.md','DB-01-a--b.md','DB-01-File.md','DB-01-中文.md','DB-01-'+'a'.repeat(121)+'.md','DB-01-topic.md\n','DATA-01-topic.md']) assert.equal(confirmedDocumentName(name,'DB'),null,name);
  assert.ok(confirmedRuleNumber('DB-999','DB'));
  for (const id of ['DB-00','DB-000','DB-1000','DATA-001','DB-001\n']) assert.equal(confirmedRuleNumber(id,'DB'),null,id);
});

