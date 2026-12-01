// ========================================================
// 1. THƯ VIỆN NỀN TẢNG REACT (Quản lý component & trạng thái)
// ========================================================
import React, { useState } from 'react';

// ========================================================
// 2. THƯ VIỆN BÊN NGOÀI (Third-party packages)
// ========================================================
// lucide-react: Bộ biểu tượng kho tài nguyên, chế độ xem lưới/danh sách, tải về, xem chi tiết và xóa
import { FolderOpen, Image as ImageIcon, Gamepad2, Map as MapIcon, RefreshCw, Wrench } from "lucide-react";

// ========================================================
// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Components & Dữ liệu)
// ========================================================
// PixelArtIcons: Bộ biểu tượng mỹ thuật pixel art cho rương kho báu, tinh thể và thanh kiếm cổ

// Định dạng ngày lưu và dung lượng ảnh.


// Tạo đường dẫn ảnh và tải các danh sách tài nguyên.
// Dựng cửa sổ chi tiết cho từng loại tài nguyên.
import { renderSpriteDetail as SpriteDetailsDialog, renderCharacterDetail, renderMapDetail } from './renderAssetDetails';

// Phiên dữ liệu và thao tác được quản lý trong hook của tính năng.
import { useProjectAssets } from './useProjectAssets';
import SpriteAssetList from './SpriteAssetList';
import ProcessedSpriteList from './ProcessedSpriteList';
import CharacterAssetList from './CharacterAssetList';
import MapAssetPanel from './MapAssetPanel';
import AiSessionLibrary from '../ai-sessions/AiSessionLibrary.jsx';

// ========================================================
// 4. ĐỊNH DẠNG GIAO DIỆN & MÀU SẮC (Stylesheets)
// ========================================================
// Kế thừa phong cách Dark Fantasy Atelier từ assets-atelier.css
import './assets-atelier.css';

/**
 * Màn hình Kho Tài Nguyên Dự Án (Project Asset Hub) — Dark Fantasy Atelier Edition.
 * Quản lý toàn bộ 3 danh mục dữ liệu được lưu trữ trong MySQL:
 * 1. Ảnh Sprite & Sheet (project_sprites, sprite_frames) - Kèm chuyển đổi Lưới 🔲 / Danh sách ☰
 * 2. Đội Hình Nhân Vật Godot (testbed_characters, testbed_character_frames)
 * 3. Bản Đồ Nền Game (testbed_maps)
 * 
 * @param {Object} props Thuộc tính truyền vào component.
 * @param {Object} props.currentProject Dự án hiện tại đang mở (chứa id, name).
 * @param {Function} [props.onLoadSpriteToWorkspace] Nạp ảnh sprite vào Workspace để tiếp tục xử lý.
 * @param {Function} [props.onDeployCharactersToGodot] Nạp danh sách nhân vật vào Godot Testbed.
 * @param {Function} [props.onSelectTab] Chuyển tab điều hướng chính của ứng dụng.
 * @param {boolean} [props.isActive] Trạng thái tab Kho Tài Nguyên đang được chọn hiển thị.
 * @returns {React.ReactElement} Giao diện Kho Tài Nguyên Dự Án.
 */
export default function ProjectAssets({
  currentProject,
  onLoadSpriteToWorkspace,
  onDeployCharactersToGodot,
  onTransferToGodot,
  onSelectTab,
  isActive = false
}) {
  // ========================================================
  // TRẠNG THÁI TAB CON & CHẾ ĐỘ XEM
  // ========================================================
  // 'ai_sessions' | 'sprites' | 'processed_sprites' | 'characters' | 'maps'
  const [activeAssetTab, setActiveAssetTab] = useState('sprites');
  // Chế độ xem của tab Ảnh Sprite: 'grid' (Lưới) | 'list' (Danh sách)
  const [viewMode, setViewMode] = useState('grid');

  const {
    sprites, singleSprites, sheetPacks, characters, mapData, selectedCharIds, setSelectedCharIds, handleDeploySelectedToGodot, loading, error, selectedSprite, setSelectedSprite, selectedCharacter, setSelectedCharacter, selectedMap, setSelectedMap, fetchAllAssets, handleOpenInWorkspace, handleReopenSingleInWorkspace, handleReopenSheetPackInWorkspace, handleOpenInGodot, handleDownloadSprite, handleDeleteSprite, handleDeleteSpriteVariant, handleDeleteCharacter, handleDeleteMap
  } = useProjectAssets({ currentProject, isActive, onLoadSpriteToWorkspace, onDeployCharactersToGodot, onTransferToGodot, onSelectTab });

  return (
    <div className="atelier-assets-root">
      {/* ========================================================
          1. THANH TIÊU ĐỀ KHO TÀI NGUYÊN DỰ ÁN
          ======================================================== */}
      <div className="atelier-assets-header">
        <div className="atelier-assets-header-title">
          <h2 className="atelier-assets-title-heading">
            <FolderOpen size={22} color="#c084fc" />
            <span>Kho tài nguyên dự án</span>
          </h2>
          <p className="atelier-assets-title-subtext">
            Quản lý, phân loại và tái sử dụng các ảnh đã tạo và xử lý trong dự án.
          </p>
        </div>

        <button
          type="button"
          className="atelier-assets-btn-refresh"
          onClick={fetchAllAssets}
          disabled={loading}
          title="Tải lại toàn bộ dữ liệu từ MySQL"
        >
          <RefreshCw size={14} className={loading ? 'spin' : ''} />
          <span>Làm mới</span>
        </button>
      </div>

      {/* Thông báo lỗi nếu có */}
      {error && (
        <div style={{
          padding: '12px 16px',
          background: 'rgba(239, 68, 68, 0.12)',
          border: '1px solid rgba(239, 68, 68, 0.35)',
          borderRadius: '10px',
          color: '#fca5a5',
          fontSize: '0.825rem'
        }}>
          ⚠️ {error}
        </div>
      )}

      {/* ========================================================
          2. THANH CHUYỂN ĐỔI 3 TAB CON (SEGMENTED TABS)
          ======================================================== */}
      <div className="atelier-assets-tabs">
        <button type="button" className={`atelier-assets-tab-btn ${activeAssetTab === 'ai_sessions' ? 'active' : ''}`}
          onClick={() => setActiveAssetTab('ai_sessions')}>
          <FolderOpen size={15} /><span>Phiên làm việc AI</span>
        </button>
        {/* Tab 1: Kho Ảnh Tạo (giữ nguyên logic & giao diện hiện tại) */}
        <button
          type="button"
          className={`atelier-assets-tab-btn ${activeAssetTab === 'sprites' ? 'active' : ''}`}
          onClick={() => setActiveAssetTab('sprites')}
        >
          <ImageIcon size={15} color={activeAssetTab === 'sprites' ? '#38bdf8' : 'currentColor'} />
          <span>Kho Ảnh Tạo</span>
          <span className="atelier-assets-tab-badge">{sprites.length}</span>
        </button>

        {/* Tab 2: Kho Ảnh Xử Lý */}
        <button
          type="button"
          className={`atelier-assets-tab-btn ${activeAssetTab === 'processed_sprites' ? 'active' : ''}`}
          onClick={() => setActiveAssetTab('processed_sprites')}
        >
          <Wrench size={15} color={activeAssetTab === 'processed_sprites' ? '#c084fc' : 'currentColor'} />
          <span>Kho Ảnh Xử Lý</span>
          <span className="atelier-assets-tab-badge">{singleSprites.length + sheetPacks.length}</span>
        </button>

        {/* Tab 2: Đội Hình Godot */}
        <button
          type="button"
          className={`atelier-assets-tab-btn ${activeAssetTab === 'characters' ? 'active' : ''}`}
          onClick={() => setActiveAssetTab('characters')}
        >
          <Gamepad2 size={15} color={activeAssetTab === 'characters' ? '#10b981' : 'currentColor'} />
          <span>Đội Hình Godot</span>
          <span className="atelier-assets-tab-badge">{characters.length}</span>
        </button>

        {/* Tab 3: Bản Đồ Nền */}
        <button
          type="button"
          className={`atelier-assets-tab-btn ${activeAssetTab === 'maps' ? 'active' : ''}`}
          onClick={() => setActiveAssetTab('maps')}
        >
          <MapIcon size={15} color={activeAssetTab === 'maps' ? '#f59e0b' : 'currentColor'} />
          <span>Bản Đồ Nền Game</span>
          <span className="atelier-assets-tab-badge">{mapData ? 1 : 0}</span>
        </button>
      </div>

      {/* ========================================================
          3. NỘI DUNG CHI TIẾT TỪNG TAB
          ======================================================== */}

      {/* --------------------------------------------------------
          TAB 1: KHO ẢNH SPRITE & SHEET (LƯỚI / DANH SÁCH)
          -------------------------------------------------------- */}
      {activeAssetTab === 'ai_sessions' && isActive && <AiSessionLibrary onShowSprite={async (id) => {
        const latest = await fetchAllAssets();
        const sprite = latest?.find((item) => item.id === id);
        setActiveAssetTab('sprites');
        if (sprite) setSelectedSprite(sprite);
        else alert('Ảnh không còn trong kho hoặc chưa tải được danh sách. Vui lòng thử lại.');
      }} />}
      {activeAssetTab === 'sprites' && (
        <SpriteAssetList currentProject={currentProject} handleDeleteSprite={handleDeleteSprite} handleDownloadSprite={handleDownloadSprite} loading={loading} onSelectTab={onSelectTab} setSelectedSprite={setSelectedSprite} setViewMode={setViewMode} sprites={sprites} viewMode={viewMode} />
      )}
      {activeAssetTab === 'processed_sprites' && (
        <ProcessedSpriteList
          currentProject={currentProject}
          singleSprites={singleSprites}
          sheetPacks={sheetPacks}
          loading={loading}
          viewMode={viewMode}
          setViewMode={setViewMode}
          onSelectTab={onSelectTab}
          onReopenSingleInWorkspace={handleReopenSingleInWorkspace}
          onReopenSheetPackInWorkspace={handleReopenSheetPackInWorkspace}
        />
      )}

      {/* --------------------------------------------------------
          TAB 2: ĐỘI HÌNH NHÂN VẬT GODOT
          -------------------------------------------------------- */}
      {activeAssetTab === 'characters' && (
        <CharacterAssetList characters={characters} handleDeleteCharacter={handleDeleteCharacter} handleDeploySelectedToGodot={handleDeploySelectedToGodot} loading={loading} onDeployCharactersToGodot={onDeployCharactersToGodot} onSelectTab={onSelectTab} selectedCharIds={selectedCharIds} setSelectedCharIds={setSelectedCharIds} setSelectedCharacter={setSelectedCharacter} />
      )}

      {/* --------------------------------------------------------
          TAB 3: BẢN ĐỒ NỀN GAME (TESTBED MAP)
          -------------------------------------------------------- */}
      {activeAssetTab === 'maps' && (
        <MapAssetPanel handleDeleteMap={handleDeleteMap} loading={loading} mapData={mapData} onSelectTab={onSelectTab} setSelectedMap={setSelectedMap} />
      )}

      {/* ========================================================
          4. CÁC CỬA SỔ MODAL XEM CHI TIẾT
          ======================================================== */}

      {/* MODAL 1: CHI TIẾT ẢNH SPRITE (PHÓNG TO & SO SÁNH) */}
      {selectedSprite && <SpriteDetailsDialog key={selectedSprite.id}
        selectedSprite={selectedSprite} projectId={currentProject.id}
        handleDeleteSpriteVariant={handleDeleteSpriteVariant}
        handleDownloadSprite={handleDownloadSprite}
        onLoadSpriteToWorkspace={onLoadSpriteToWorkspace}
        handleOpenInWorkspace={handleOpenInWorkspace}
        handleOpenInGodot={handleOpenInGodot}
        onClose={() => setSelectedSprite(null)}
      />}

      {/* MODAL 2: CHI TIẾT 15 Ô FRAME CỦA NHÂN VẬT GODOT */}
      {selectedCharacter && renderCharacterDetail({
        selectedCharacter,
        onSelectTab,
        onClose: () => setSelectedCharacter(null)
      })}

      {/* MODAL 3: PHÓNG TO BẢN ĐỒ NỀN */}
      {selectedMap && renderMapDetail({
        selectedMap,
        onClose: () => setSelectedMap(null)
      })}
    </div>
  );
}
