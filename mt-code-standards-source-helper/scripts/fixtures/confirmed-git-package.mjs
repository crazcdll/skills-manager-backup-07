// Isolated producer fixture for the Board importer. Only Code authentication and Git reads
// are substituted; prepare, preview, confirm, package and validate run the production CLI.
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { pathToFileURL } from 'node:url';
import { main } from '../source-helper.mjs';
import { readSource } from '../source-reader.mjs';
export async function buildConfirmedGitFixture(output, { repair = false } = {}) {
  const work = await mkdtemp(join(tmpdir(), 'helper-git-v3-'));
  const root = join(work, 'workspace');
  const source = '## DB-037 保留查询条件\n查询必须保留条件。\n\n## DB-205 校验索引\n执行前必须校验索引。\n';
  const request = {schema_version:'source-helper-request/v2',source_url:'https://dev.sankuai.com/code/repo-detail/~fixture/rules/file/detail?path=docs%2FDB-07-index-safety.md&branch=refs%2Fheads%2Fmain',selection_type:'file',actor_mis:'fixture.user'};
  if (repair) request.source_url = request.source_url.replace('DB-07-index-safety.md','database.md');
  const fetchImpl = async (url) => {
    if (String(url).includes('/whoami?')) return Response.json({code:200,data:{subject:'fixture.user'}});
    if (String(url).includes('/commits?')) return Response.json({values:[{id:'1'.repeat(40)}]});
    if (String(url).includes('/raw/')) return new Response(source);
    throw Error('unexpected fixture endpoint');
  };
  try {
    const requestPath = join(work,'request.json'); await writeFile(requestPath, JSON.stringify(request));
    await main(['prepare','--request',requestPath,'--workspace',root],{readSourceImpl: (r) => readSource(r,{fetchImpl,tokenProvider:()=> 'synthetic-ticket'})});
    const {source:frozen, units} = JSON.parse(await readFile(join(root,'semantic-input.json')));
    const rules = ['保留查询条件','校验索引'].map((title,i) => {
      const unit = units.find(u => u.text.includes(title));
      return {rule_ref:'rule_' + i, document_ref:'doc_one', title, execution_level:'mandatory', category_key:'DB', category_name:'数据库', rule_type:'Model Request', tech_stacks:['java'],stages:['coding','cr'],applicability_tags:[],body:[{type:'markdown',text:unit.text.split('\n')[1],provenance:{origin:'source_extract',unit_refs:[unit.unit_ref],reason:''}}],omissions:['good','bad'].map(role => ({role,reason:'此合成原文没有示例。'}))};
    });
    const draft = {schema_version:'source-helper-draft/v1',content:{documents:[{document_ref:'doc_one', source_ref:frozen.files[0].source_ref,title:'索引安全',description:'修改查询或索引时查阅',category_key:'DB',category_name:'数据库',rule_type:'Model Request',content:rules.map(r => ({type:'rule',rule_ref:r.rule_ref}))}],rules,coverage:units.map((u) => ({unit_ref:u.unit_ref,disposition:'included',targets:[rules[u.text.includes('DB-205') ? 1 : 0].rule_ref],reason:''})),resolutions:[{question_ref:'omission_confirmed',kind:'omission',decision:'保留空示例',explanation:'合成测试的确认记录',affected_refs:rules.map(r => r.rule_ref)}]},index_entries:[{document_ref:'doc_one',scene:'检查数据库查询或索引时'}],open_questions:[]};
    await writeFile(join(root,'draft.json'),JSON.stringify(draft));
    if (repair) {
      await main(['preview','--workspace',root]);
      const blocked = JSON.parse(await readFile(join(root,'state.json')));
      if (blocked.status !== 'needs_input') throw Error('invalid source filename did not block packaging');
      draft.naming_repairs = [{action:'helper_repair',target_ref:'doc_one',value:'DB-07-index-safety.md',reason:'合成测试模拟用户授权助手只修改整理稿的文件名。'}];
      await writeFile(join(root,'draft.json'),JSON.stringify(draft));
    }
    await main(['preview','--workspace',root]);
    const state = JSON.parse(await readFile(join(root,'state.json')));
    if (state.status !== 'preview_ready') throw Error(await readFile(join(root,'validation-report.json'),'utf8'));
    await main(['confirm','--workspace',root,'--preview-digest',state.preview_digest,'--user-confirmed']);
    await main(['package','--workspace',root,'--output',output]);
    await main(['validate','--package',output]);
    return await readFile(output);
  } finally { await rm(work,{recursive:true,force:true}); }
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) await buildConfirmedGitFixture(resolve(process.argv[2]), { repair: process.argv[3] === "repair" });

