// A deliberately small set of unambiguous reading templates. Unhandled frames
// retain their reviewed wording; ARG numbers alone do not define global roles.
export function semanticLine(card) {
  const frame = card.semantic_expression;
  if (!frame) return null;
  const {ARG0: left, ARG1: right, ...rest} = frame.args;
  if (!left || !right || !frame.topology.some(pair => pair[0] === 'ARG0' && pair[1] === 'ARG1')) return null;
  let operator;
  if (['POSITIVE_CORRELATION', 'NEGATIVE_CORRELATION'].includes(frame.predicate)) {
    operator = frame.predicate === 'POSITIVE_CORRELATION' ? '↔ [+]' : '↔ [−]';
  } else if (frame.predicate === 'DIFFER' &&
      (right.ground_ids?.includes('G_chance_auc') || (left.kind === 'F' && right.kind === 'F'))) {
    operator = 'vs';
  } else {
    return null;
  }
  const text = `${left.expression} ${right.expression}`.toLowerCase();
  const context = Object.values(rest).filter(row => !text.includes(row.expression.toLowerCase()));
  for (const group of card.reading_groups ?? []) {
    if (group.label === 'Inherited settings' || group.label === 'Conditions') context.push(...group.rows);
  }
  return {left, right, operator,
    context: [...new Map(context.map(row => [row.expression, row])).values()]};
}
