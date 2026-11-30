// Small, safe Markdown renderer for AI reviews: escapes all HTML first, then
// supports headings, bold/italic, inline code, code blocks and lists.
function renderMarkdown(markdown) {
    const escape = text => text
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    const inline = text => escape(text)
        .replace(/`([^`]+)`/g, '<code dir="ltr">$1</code>')
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');

    const output = [];
    let list = null;
    let code = null;
    const closeList = () => {
        if (list) { output.push(`</${list}>`); list = null; }
    };
    const flushCode = () => {
        output.push('<pre dir="ltr"><code>' + escape(code.join('\n')) + '</code></pre>');
        code = null;
    };

    for (const line of (markdown || '').replace(/\r\n/g, '\n').split('\n')) {
        if (code !== null) {
            if (/^\s*```/.test(line)) flushCode(); else code.push(line);
            continue;
        }
        if (/^\s*```/.test(line)) { closeList(); code = []; continue; }

        let match;
        if ((match = line.match(/^(#{1,4})\s+(.*)$/))) {
            closeList();
            const level = Math.min(match[1].length + 1, 5);
            output.push(`<h${level} dir="auto">${inline(match[2])}</h${level}>`);
        } else if ((match = line.match(/^\s*[-*]\s+(.*)$/))) {
            if (list !== 'ul') { closeList(); output.push('<ul>'); list = 'ul'; }
            output.push(`<li dir="auto">${inline(match[1])}</li>`);
        } else if ((match = line.match(/^\s*\d+[.)]\s+(.*)$/))) {
            if (list !== 'ol') { closeList(); output.push('<ol>'); list = 'ol'; }
            output.push(`<li dir="auto">${inline(match[1])}</li>`);
        } else {
            closeList();
            if (line.trim()) output.push(`<p dir="auto">${inline(line)}</p>`);
        }
    }
    if (code !== null) flushCode();
    closeList();
    return output.join('\n');
}
