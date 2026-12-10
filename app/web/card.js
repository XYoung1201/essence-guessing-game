// Both the end-of-round card and the journal show the learner's own evidence.
export function cardFields(card) {
  const calibration = card.calibration || {};
  const notes = new Set([card.insight, card.transfer].filter(Boolean));
  const reflection = (card.reflection || '')
    .split('\n')
    .filter((line) => !notes.has(line))
    .join('\n');
  function confidence(value) {
    return typeof value === 'number' ? value + ' / 5' : value;
  }
  const fields = [
    ['词卡释义', card.definition],
    ['我的解释', card.explanation],
    ['我给的正例', card.example],
    ['我划的边界', card.boundary],
    ['居民复述', card.retelling],
    ['命名理由', card.rationale],
    ['我的发现', card.insight],
    ['我的回望', reflection],
    ['我封存的猜想', card.prediction],
    ['改变条件后的预测', card.testPrediction],
    ...(typeof calibration.before === 'number' && typeof calibration.after === 'number'
      ? [['把握变化', calibration.before + ' → ' + calibration.after + ' / 5']]
      : [['事前把握', confidence(calibration.before)], ['事后把握', confidence(calibration.after)]]),
    ...(card.practice || []).map(({ label, text }) => [label, text]),
    ...(card.milestones || []).map(({ island, name }) => [island, name]),
    [card.mode ? '迁移一题' : '我的迁移', card.transfer],
    ['带走的一题', card.takeaway],
    ['核对方式', card.evaluation],
  ];
  return fields.filter(([, value]) => typeof value === 'string' && value.trim());
}
