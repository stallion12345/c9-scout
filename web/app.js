const status = document.querySelector('#status');
const evidence = document.querySelector('#evidence');

async function loadAggregate() {
  try {
    const response = await fetch('./public/data/summary.json');
    if (!response.ok) {
      return;
    }

    const aggregate = await response.json();
    if (!Number.isFinite(aggregate.n_rounds)
      || !Number.isFinite(aggregate.n_matches)
      || aggregate.filters === undefined) {
      status.textContent = 'The aggregate is missing required evidence fields.';
      return;
    }

    document.querySelector('#round-count').textContent = aggregate.n_rounds;
    document.querySelector('#match-count').textContent = aggregate.n_matches;
    document.querySelector('#filters').textContent = Array.isArray(aggregate.filters)
      ? aggregate.filters.join(', ')
      : JSON.stringify(aggregate.filters);
    status.textContent = 'Evidence for this aggregate';
    evidence.hidden = false;
  } catch {
    status.textContent = 'Aggregate data could not be loaded.';
  }
}

loadAggregate();