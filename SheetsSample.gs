/** Simulated refresh. No outbound requests, triggers, accounts or API keys. */
const IND_HEADERS = ['period','region','indicator','value','unit','status'];
function transformIndicatorFixture(payload) {
  function exact(obj, expected) {
    return obj && typeof obj === 'object' && !Array.isArray(obj) &&
      Object.keys(obj).sort().join('|') === [...expected].sort().join('|');
  }
  if (!exact(payload,['schema_version','source','observations']) || payload.schema_version !== 1 ||
      payload.source !== 'simulated-indicators-v1' || !Array.isArray(payload.observations) ||
      !payload.observations.length || payload.observations.length > 5000) throw Error('Unexpected schema or source');
  const units = new Map([['Library visits','visits'],['Library events','events']]);
  const seen = new Set(), rows = [];
  for (const x of payload.observations) {
    if (!exact(x,IND_HEADERS.slice(0,5)) || typeof x.period !== 'string' ||
      !/^[1-9][0-9]{3}-(?:0[1-9]|1[0-2])$/.test(x.period) || !['North','South'].includes(x.region) ||
      !units.has(x.indicator) || units.get(x.indicator) !== x.unit ||
      (x.value !== null && (!Number.isInteger(x.value) || x.value < 0 || x.value > 1e9))) {
      throw Error('Invalid observation');
    }
    const key = [x.period,x.region,x.indicator].join('|');
    if (seen.has(key)) throw Error('Duplicate grain');
    seen.add(key);
    rows.push([x.period,x.region,x.indicator,x.value === null ? '' : x.value,x.unit,x.value === null ? 'missing' : 'observed']);
  }
  return rows.sort((a,b) => {
    const x=a.slice(0,3).join('|'),y=b.slice(0,3).join('|');
    return x<y?-1:x>y?1:0;
  });
}
function refreshSimulatedIndicators() {
  const lock=LockService.getDocumentLock();
  if (!lock.tryLock(5000)) throw Error('A refresh is already running');
  try {
    const wb=SpreadsheetApp.getActive();
    const source=wb.getSheetByName('Simulation Input');
    if (!source) throw Error('Paste the JSON fixture into Simulation Input!A1');
    const raw=source.getRange('A1').getValue();
    if (typeof raw !== 'string' || raw.length > 1000000) throw Error('Invalid fixture text');
    const rows=[IND_HEADERS,...transformIndicatorFixture(JSON.parse(raw))];
    let out=wb.getSheetByName('Simulated Indicators');
    if (!out) out=wb.insertSheet('Simulated Indicators');
    const previous=out.getLastRow();
    if (previous && (out.getLastColumn()!==6 || previous>5001 ||
        JSON.stringify(out.getRange(1,1,1,6).getValues()[0])!==JSON.stringify(IND_HEADERS))) {
      throw Error('Refusing to overwrite an unrelated sheet');
    }
    if (previous === rows.length &&
        JSON.stringify(out.getRange(1,1,previous,6).getValues())===JSON.stringify(rows)) return rows.length-1;
    const count=rows.length-1, target=Math.max(previous,rows.length);
    if (target>out.getMaxRows()) out.insertRowsAfter(out.getMaxRows(),target-out.getMaxRows());
    while (rows.length<target) rows.push(Array(6).fill(''));
    out.getRange(1,1,target,1).setNumberFormat('@');
    out.getRange(1,1,target,6).setValues(rows);
    return count;
  } finally { lock.releaseLock(); }
}
