// 1. THƯ VIỆN NỀN TẢNG REACT (Vùng đọc bài viết)
import React from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Điều hướng quay lại)
import { ArrowLeft } from 'lucide-react';
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Các khối nội dung hiện có)
import GuideBlockRenderer from './GuideBlockRenderer';
// 4. ĐỊNH DẠNG GIAO DIỆN (Kế thừa help-center.css)

/** Dựng nội dung theo bài đang chọn, giữ bài viết và nền cùng một hệ giao diện. */
export default function renderGuideArticle({ categoryTitle, article, onBackToOverview }) {
  return <article className="help-article">
    <button type="button" className="help-article-back" onClick={onBackToOverview}><ArrowLeft size={16} />Tất cả hướng dẫn</button>
    <header className="help-article-header"><span className="help-eyebrow">{categoryTitle}</span>
      <h1>{article.title}</h1><p>{article.summary}</p>
    </header>
    <div className="help-article-blocks">{article.blocks?.map((block, index) => <GuideBlockRenderer key={index} block={block} />)}</div>
  </article>;
}
