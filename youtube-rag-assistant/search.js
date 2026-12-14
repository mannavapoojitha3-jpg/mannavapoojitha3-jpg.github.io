// Keyword retrieval over HR policy sections (TF-IDF style scoring).
(function (root) {
  const STOP = new Set(['a','an','the','is','are','am','of','to','in','on','for','and','or','my','me','i','do','does','can','how','what','when','who','was','be','it','this','that','with','at','by','from','about','get','much','many','should','will','if','there','we','our','you','your']);

  function tokenize(text) {
    return (text.toLowerCase().match(/[a-z0-9]+/g) || []).filter(t => !STOP.has(t));
  }

  function buildIndex(data) {
    const chunks = [];
    data.policies.forEach(p => p.sections.forEach(s => {
      const body = tokenize(p.title + ' ' + s.heading + ' ' + s.text);
      chunks.push({ policy: p.title, heading: s.heading, text: s.text, tokens: body });
    }));
    const df = {};
    chunks.forEach(c => new Set(c.tokens).forEach(t => { df[t] = (df[t] || 0) + 1; }));
    const N = chunks.length;
    return { chunks, df, N };
  }

  function search(index, query, topK) {
    const qTokens = [...new Set(tokenize(query))];
    if (!qTokens.length) return [];
    const scored = index.chunks.map(c => {
      const tf = {};
      c.tokens.forEach(t => { tf[t] = (tf[t] || 0) + 1; });
      let score = 0;
      qTokens.forEach(q => {
        if (tf[q]) {
          const idf = Math.log(1 + index.N / (index.df[q] || 1));
          score += (1 + Math.log(tf[q])) * idf;
        }
      });
      return { chunk: c, score };
    }).filter(r => r.score > 0);
    scored.sort((a, b) => b.score - a.score);
    return scored.slice(0, topK || 3);
  }

  const api = { tokenize, buildIndex, search };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.HRSearch = api;
})(typeof window !== 'undefined' ? window : globalThis);
