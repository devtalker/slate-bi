export function boardTemplate(subject: string) {
  return `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>数据概览</title>
  <script src="/static/slate-sdk.js"></script>
  <style>
    body { margin: 5%; background: #f6f7fb; color: #202238; font: 14px/1.6 system-ui }
    section { background: white; padding: 24px; border-radius: 14px; overflow: auto }
    small { color: #6351d8; font-weight: 600; letter-spacing: 2px }
    table { width: 100%; border-collapse: collapse; white-space: nowrap }
    td, th { padding: 10px; text-align: left; border-bottom: 1px solid #e7e9f1 }
    th { background: #f6f7fb }
  </style>
</head>
<body>
  <small>SLATE BI</small>
  <h1>数据概览</h1>
  <section id="report">从编辑器右侧插入数据集查询，即可预览前 20 行。</section>
  <script>
    slate.configure({ subject: ${JSON.stringify(subject)} });

    async function render(query) {
      const report = document.getElementById("report");
      report.textContent = "加载中…";
      try {
        const { rows } = await query;
        if (!rows.length) {
          report.textContent = "暂无数据";
          return;
        }
        const table = document.createElement("table");
        const fields = Object.keys(rows[0]);
        const header = table.insertRow();
        for (const key of fields) {
          header.appendChild(document.createElement("th")).textContent = key;
        }
        for (const row of rows.slice(0, 20)) {
          const tr = table.insertRow();
          for (const key of fields) tr.insertCell().textContent = row[key] ?? "—";
        }
        report.replaceChildren(table);
      } catch (error) {
        report.textContent = error.message;
      }
    }

    // 在此插入查询
  </script>
</body>
</html>`;
}
