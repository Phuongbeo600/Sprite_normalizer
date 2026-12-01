// 1. THƯ VIỆN NỀN TẢNG REACT (Điều hướng và tìm kiếm trong hướng dẫn)
import React, { useMemo, useRef, useState } from 'react';
// 2. THƯ VIỆN BÊN NGOÀI (Biểu tượng đồng bộ với ứng dụng)
import { ArrowLeft, ArrowRight, BookOpen, ChevronDown, Gamepad2, Image, Search, ScanSearch, Sparkles, Users, X } from 'lucide-react';
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Dữ liệu và vùng đọc)
import { HELP_GUIDE_CATEGORIES } from '../../constants/helpGuidesData';
import renderGuideArticle from './renderGuideArticle';
// 4. ĐỊNH DẠNG GIAO DIỆN (Kính tím trên ảnh nền người dùng cung cấp)
import './help-center.css';

const icons = { Sparkles, ScanSearch, Image, Gamepad2, Users, BookOpen };
const normalize = (text) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase();

/** Điều phối danh mục, tìm kiếm không dấu và điều hướng bài viết theo luồng dự án. */
export default function HelpCenter({ onBack }) {
  const mainScrollRef = useRef(null);
  const [selected, setSelected] = useState(null);
  const [query, setQuery] = useState('');
  const [expanded, setExpanded] = useState(() => Object.fromEntries(HELP_GUIDE_CATEGORIES.map((category) => [category.id, true])));
  const articles = useMemo(() => HELP_GUIDE_CATEGORIES.flatMap((category) => category.articles.map((article) => ({ category, article }))), []);
  const results = useMemo(() => {
    const keyword = normalize(query.trim());
    return keyword ? articles.filter(({ category, article }) => normalize(`${category.title} ${article.title} ${article.summary} ${JSON.stringify(article.blocks)}`).includes(keyword)) : [];
  }, [query, articles]);
  const active = articles.find(({ article }) => article.id === selected);
  const scrollTop = () => mainScrollRef.current?.scrollTo({ top: 0, behavior: 'smooth' });
  const openArticle = (id) => { setSelected(id); setQuery(''); scrollTop(); };
  const overview = () => { setSelected(null); setQuery(''); scrollTop(); };
  return <div className="atelier-app-layout help-center">
    <header className="help-topbar">
      <button type="button" className="help-back" onClick={onBack}><ArrowLeft size={17} /><span>Quay lại ứng dụng</span></button>
      <button type="button" className="help-brand" onClick={overview}><BookOpen size={19} /><span>Hướng dẫn sử dụng</span></button>
      <span className="help-topbar-note">Sprite AI Normalizer</span>
    </header>
    <div className="help-layout">
      <aside className="help-sidebar" aria-label="Danh mục hướng dẫn">
        <button type="button" className="help-overview-link" onClick={overview}>Tổng quan quy trình</button>
        <nav aria-label="Bài viết hướng dẫn">
          {HELP_GUIDE_CATEGORIES.map((category, index) => {
            const Icon = icons[category.icon] || BookOpen;
            return <section className="help-nav-group" key={category.id}>
              <button type="button" className="help-nav-heading" aria-expanded={expanded[category.id]}
                aria-controls={`help-nav-${category.id}`} onClick={() => setExpanded((previous) => ({ ...previous, [category.id]: !previous[category.id] }))}>
                <Icon size={17} /><span>{index + 1}. {category.title}</span><ChevronDown size={15} className={expanded[category.id] ? '' : 'is-collapsed'} />
              </button>
              {expanded[category.id] && <div className="help-nav-articles" id={`help-nav-${category.id}`}>
                {category.articles.map((article) => <button type="button" key={article.id} aria-current={selected === article.id ? 'page' : undefined}
                  onClick={() => openArticle(article.id)}>{article.title}</button>)}
              </div>}
            </section>;
          })}
        </nav>
      </aside>
      <main className="help-main" ref={mainScrollRef}>
        <div className="help-content">
          {active ? renderGuideArticle({ categoryTitle: active.category.title, article: active.article, onBackToOverview: overview }) : <>
            <section className="help-hero">
              <span className="help-eyebrow"><BookOpen size={15} /> Cẩm nang dự án</span>
              <h1>Từ ảnh mẫu đến nhân vật chuyển động</h1>
              <p>Đi từng bước: đo ảnh, phân tích màu, viết prompt, tạo và chỉnh sửa sprite, rồi thử nghiệm trước khi xuất sang Godot.</p>
              <form className="help-search" role="search" onSubmit={(event) => { event.preventDefault(); if (results[0]) openArticle(results[0].article.id); }}>
                <Search size={20} aria-hidden="true" />
                <input aria-label="Tìm hướng dẫn" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm cách đo ảnh, lưu phiên, chọn API…" />
                {query && <button type="button" className="help-clear" aria-label="Xoá tìm kiếm" onClick={() => setQuery('')}><X size={17} /></button>}
                <button type="submit" className="help-search-submit">Tìm kiếm</button>
              </form>
            </section>
            {query.trim() ? <section className="help-results" aria-live="polite">
              <h2>Kết quả tìm kiếm <span>({results.length})</span></h2>
              {!results.length && <div className="help-empty">Chưa tìm thấy hướng dẫn phù hợp. Thử “API”, “số đo”, “lưu phiên” hoặc “Godot”.</div>}
              {results.map(({ category, article }) => <button type="button" className="help-result" key={article.id} onClick={() => openArticle(article.id)}>
                <span>{category.title}</span><strong>{article.title}</strong><p>{article.summary}</p><ArrowRight size={17} />
              </button>)}
            </section> : <>
              <section className="help-quickstart" aria-labelledby="help-quickstart-title">
                <div><span className="help-eyebrow">Bắt đầu tại đây</span><h2 id="help-quickstart-title">Một luồng làm việc, sáu bước</h2></div>
                <button type="button" onClick={() => openArticle('concepts')}>Xem quy trình đầy đủ <ArrowRight size={16} /></button>
                <ol>{[['Ảnh mẫu', 'anatomy-metrics'], ['Đo và màu', 'anatomy-metrics'], ['Prompt và AI', 'write-and-generate'], ['Chỉnh sửa', 'bounding-box-anchor'], ['Lưu dự án', 'ai-sessions'], ['Thử và xuất', 'godot-testbed']].map(([label, id], index) =>
                  <li key={label}><button type="button" onClick={() => openArticle(id)}><span>{String(index + 1).padStart(2, '0')}</span>{label}</button></li>)}</ol>
              </section>
              <section aria-labelledby="help-categories-title">
                <div className="help-section-heading"><h2 id="help-categories-title">Chọn phần bạn đang làm</h2><p>Các mục được xếp theo thứ tự thao tác trong dự án.</p></div>
                <div className="help-category-grid">{HELP_GUIDE_CATEGORIES.map((category, index) => {
                  const Icon = icons[category.icon] || BookOpen;
                  return <button type="button" className="help-category-card" key={category.id} onClick={() => openArticle(category.articles[0].id)}>
                    <div className="help-card-top"><span className="help-card-icon"><Icon size={23} /></span><span className="help-card-number">0{index + 1}</span></div>
                    <h3>{category.title}</h3><p>{category.description}</p>
                    <div className="help-card-footer"><span>Xem hướng dẫn <ArrowRight size={15} /></span><span>{category.articles.length} bài</span></div>
                  </button>;
                })}</div>
              </section>
            </>}
          </>}
        </div>
      </main>
    </div>
  </div>;
}
