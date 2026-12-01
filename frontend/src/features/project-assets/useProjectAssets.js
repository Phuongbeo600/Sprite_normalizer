// 1. THƯ VIỆN NỀN TẢNG (Quản lý phiên làm việc React)
import { useState, useEffect, useRef, useCallback } from "react";

// 2. THƯ VIỆN BÊN NGOÀI (Không sử dụng)

// 3. THÀNH PHẦN NỘI BỘ DỰ ÁN (Dữ liệu và yêu cầu của tính năng)
import { fetchAssetList, requestSpriteFrames, fetchSpriteFile, fetchSingleAssetFile, fetchWorkspaceSheetReopenPayload, requestDeleteSprite, requestDeleteSpriteVariant, requestDeleteCharacter, requestDeleteMap, fetchAssetMap } from './assetRequests';
import { buildWorkspaceSheetPayload } from './assetMetadata';

// 4. ĐỊNH DẠNG GIAO DIỆN / CẤU HÌNH (Không sử dụng)

/** Sở hữu trạng thái và thao tác của phiên; giữ nguyên thứ tự hiệu ứng hiện tại. */
export function useProjectAssets({ currentProject, isActive, onLoadSpriteToWorkspace, onDeployCharactersToGodot, onTransferToGodot, onSelectTab }) {
  const activeProjectId = useRef(currentProject?.id);
  activeProjectId.current = currentProject?.id;
  // ========================================================
  // TRẠNG THÁI DỮ LIỆU TỪ MYSQL
  // ========================================================
  const [sprites, setSprites] = useState([]);
  const [singleSprites, setSingleSprites] = useState([]);
  const [sheetPacks, setSheetPacks] = useState([]);
  const [characters, setCharacters] = useState([]);
  const [mapData, setMapData] = useState(null);

  // Danh sách ID các nhân vật được tích chọn để đưa vào phòng thử nghiệm Godot
  const [selectedCharIds, setSelectedCharIds] = useState(new Set());

  // Tự động tích chọn tất cả nhân vật khi danh sách characters tải xong
  useEffect(() => {
    if (characters && characters.length > 0) {
      setSelectedCharIds(new Set(characters.map((c) => c.id)));
    } else {
      setSelectedCharIds(new Set());
    }
  }, [characters]);

  /**
   * Đưa danh sách các nhân vật đã tích chọn sang phòng thử nghiệm Godot.
   */
  const handleDeploySelectedToGodot = () => {
    if (selectedCharIds.size === 0) return;
    if (onDeployCharactersToGodot) {
      onDeployCharactersToGodot(Array.from(selectedCharIds));
    } else if (onSelectTab) {
      onSelectTab('godot_testbed');
    }
  };

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // ========================================================
  // TRẠNG THÁI MODAL CHI TIẾT
  // ========================================================
  const [selectedSprite, setSelectedSprite] = useState(null);
  const [selectedCharacter, setSelectedCharacter] = useState(null);
  const [selectedMap, setSelectedMap] = useState(null);

  // ========================================================
  // TẢI TOÀN BỘ TÀI NGUYÊN TỪ CƠ SỞ DỮ LIỆU MYSQL
  // ========================================================
  const fetchAllAssets = useCallback(async () => {
    if (!currentProject?.id) return;
    setLoading(true);
    setError('');

    const projectId = currentProject.id;

    try {
      // 2. Lấy danh sách Ảnh Sprite & Sheet (Kho Ảnh Tạo)
      const sPromise = fetchAssetList(`/api/sprites?project_id=${projectId}`, 'sprites');

      // 2b. Lấy danh sách Ảnh Đơn & Bộ Sheet đã lưu trong Kho Ảnh Xử Lý
      const singlePromise = fetchAssetList(`/api/workspace/single-sprites?project_id=${projectId}`, 'items');
      const sheetPackPromise = fetchAssetList(`/api/workspace/sheet-packs?project_id=${projectId}`, 'items');

      // 3. Lấy danh sách Nhân vật Godot
      const cPromise = fetchAssetList(`/api/testbed/characters?project_id=${projectId}`, 'characters');

      // 4. Lấy thông tin Bản đồ nền
      const mPromise = fetchAssetMap(projectId);

      const [sRes, singleRes, sheetRes, cRes, mRes] = await Promise.all([
        sPromise,
        singlePromise,
        sheetPackPromise,
        cPromise,
        mPromise,
      ]);

      setSprites(sRes);
      setSingleSprites(singleRes);
      setSheetPacks(sheetRes);
      setCharacters(cRes);
      setMapData(mRes);
      return sRes;
    } catch (err) {
      setError(err.message || 'Lỗi khi đồng bộ tài nguyên từ MySQL.');
    } finally {
      setLoading(false);
    }
  }, [currentProject?.id]);

  // Tự động tải lại dữ liệu mới nhất từ MySQL khi màn hình tải lần đầu hoặc khi người dùng chuyển sang tab này
  const previousProjectId = useRef();
  useEffect(() => {
    const projectId = currentProject?.id;
    if (isActive || previousProjectId.current !== projectId) {
      fetchAllAssets();
    }
    previousProjectId.current = projectId;
  }, [isActive, fetchAllAssets]);

  // Đồng bộ tức thì Kho Ảnh Đơn, Kho Ảnh Sheet & Kho Map khi người dùng vừa lưu
  useEffect(() => {
    const handleWorkspaceSaved = (event) => {
      if (Number(event.detail?.projectId) === Number(activeProjectId.current)) {
        fetchAllAssets();
      }
    };
    window.addEventListener('sprite:single-saved', handleWorkspaceSaved);
    window.addEventListener('sprite:sheet-saved', handleWorkspaceSaved);
    window.addEventListener('sprite:map-saved', handleWorkspaceSaved);
    return () => {
      window.removeEventListener('sprite:single-saved', handleWorkspaceSaved);
      window.removeEventListener('sprite:sheet-saved', handleWorkspaceSaved);
      window.removeEventListener('sprite:map-saved', handleWorkspaceSaved);
    };
  }, [fetchAllAssets]);

  // ========================================================
  // CÁC THAO TÁC XỬ LÝ (ACTION HANDLERS)
  // ========================================================

  /**
   * Tải nguyên vẹn ảnh đơn từ Kho Ảnh Đơn và mở lại trong chế độ xử lý ảnh đơn tại Workspace.
   *
   * @param {Object} singleItem Bản ghi ảnh đơn đã lưu.
   * @returns {Promise<boolean>} True nếu nạp thành công vào Workspace.
   */
  const handleReopenSingleInWorkspace = async (singleItem) => {
    if (!onLoadSpriteToWorkspace || !currentProject?.id) return false;
    try {
      const file = await fetchSingleAssetFile(currentProject.id, singleItem);
      onLoadSpriteToWorkspace(file, null, {
        targetMode: 'single',
        singleAssetId: singleItem.id,
      });
      return true;
    } catch (err) {
      alert('Lỗi mở lại ảnh đơn vào xưởng: ' + err.message);
      return false;
    }
  };

  /**
   * Tải bộ frame đã lưu từ Kho Ảnh Sheet và mở lại trong chế độ Sprite Sheet tại Workspace.
   *
   * @param {Object} pack Bản ghi bộ ảnh Sheet.
   * @returns {Promise<boolean>} True nếu nạp thành công vào Workspace.
   */
  const handleReopenSheetPackInWorkspace = async (pack) => {
    if (!onLoadSpriteToWorkspace || !currentProject?.id) return false;
    try {
      const { file, sheetPayload } = await fetchWorkspaceSheetReopenPayload(currentProject.id, pack);
      onLoadSpriteToWorkspace(file, null, sheetPayload);
      return true;
    } catch (err) {
      alert('Lỗi mở lại bộ ảnh Sheet vào xưởng: ' + err.message);
      return false;
    }
  };

  /**
   * Tải ảnh sprite từ backend và chuyển vào Workspace để tiếp tục xử lý.
   * @param {Object} sprite Bản ghi sprite
   */
  const handleOpenInWorkspace = async (sprite, variant = sprite.has_processed ? 'processed' : 'raw') => {
    if (!onLoadSpriteToWorkspace) return false;
    try {
      const file = await fetchSpriteFile(currentProject.id, sprite, 'sprite.png', variant);

      // Nếu sprite này có các frame con cắt rời trong CSDL MySQL, tải kèm trọn bộ frame
      let sheetPayload = null;
      const useSavedFrames = variant === 'processed' || (!sprite.has_processed && sprite.status === 'sliced_pack');
      if (useSavedFrames && (sprite.frame_count > 0 || sprite.is_sheet)) {
        try {
          const framesRes = await requestSpriteFrames(sprite.id);
          if (framesRes.ok) {
            const framesData = await framesRes.json();
            if (framesData?.frames && framesData.frames.length > 0) {
              sheetPayload = buildWorkspaceSheetPayload(sprite, framesData.frames);
            }
          }
        } catch (fetchFramesErr) {
          console.warn('Không thể kéo danh sách frame con từ CSDL:', fetchFramesErr);
        }
      }

      onLoadSpriteToWorkspace(file, null, sheetPayload);
      return true;
    } catch (err) {
      alert('Lỗi nạp ảnh vào Workspace: ' + err.message);
      return false;
    }
  };

  /**
   * Tải ảnh sprite từ backend và chuyển thẳng vào phòng Thử nghiệm Godot.
   * @param {Object} sprite Bản ghi sprite
   */
  const handleOpenInGodot = async (sprite, variant = sprite.has_processed ? 'processed' : 'raw') => {
    if (!onTransferToGodot) {
      if (onSelectTab) onSelectTab('godot_testbed');
      return false;
    }
    try {
      const file = await fetchSpriteFile(currentProject.id, sprite, 'character_sheet.png', variant);
      onTransferToGodot(file);
      return true;
    } catch (err) {
      alert('Lỗi nạp ảnh vào Godot Testbed: ' + err.message);
      return false;
    }
  };

  /**
   * Tải tệp ảnh PNG về máy tính người dùng (kèm JWT header nếu dự án có chủ sở hữu).
   * @param {Object} sprite Bản ghi sprite
   * @param {boolean} isProcessed Cờ tải ảnh đã qua xử lý
   */
  const handleDownloadSprite = async (sprite, isProcessed = false) => {
    const useProcessed = Boolean(isProcessed && sprite.has_processed);
    const filename = `${sprite.name || 'sprite'}${useProcessed ? '_processed' : '_raw'}.png`;
    try {
      const file = await fetchSpriteFile(
        currentProject.id,
        sprite,
        filename,
        useProcessed ? 'processed' : 'raw'
      );
      const url = URL.createObjectURL(file);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      alert(err.message || 'Không thể tải ảnh PNG về máy.');
    }
  };

  /**
   * Xóa một bức ảnh sprite khỏi MySQL.
   * @param {number} spriteId Mã ảnh
   * @param {string} spriteName Tên ảnh
   */
  const handleDeleteSprite = async (spriteId, spriteName) => {
    if (!window.confirm(`Xoá toàn bộ bản lưu "${spriteName}", gồm ảnh gốc, ảnh đã xử lý và tất cả frame đi kèm?`)) {
      return;
    }
    try {
      const res = await requestDeleteSprite(currentProject.id, spriteId);
      if (!res.ok) throw new Error('Lỗi khi xóa ảnh');
      const data = await res.json();
      if (data.status !== 'success') throw new Error('Không thể xoá bản lưu.');
      setSprites((prev) => prev.filter((s) => s.id !== spriteId));
      if (selectedSprite?.id === spriteId) setSelectedSprite(null);
    } catch (err) {
      alert(err.message || 'Lỗi khi xóa ảnh khỏi MySQL.');
    }
  };

  /** Xoá một ảnh trong chi tiết, đồng bộ danh sách và cửa sổ từ phản hồi máy chủ. */
  const handleDeleteSpriteVariant = async (sprite, variant) => {
    const label = variant === 'raw' ? 'ảnh gốc' : 'ảnh đã xử lý và các frame đi kèm';
    const last = variant === 'raw' ? !sprite.has_processed : !sprite.has_raw;
    const message = `Xoá ${label} của "${sprite.name}"?` +
      (last ? ' Đây là ảnh cuối cùng, toàn bộ bản lưu sẽ được xoá.' : ' Ảnh còn lại được giữ nguyên.');
    if (!window.confirm(message)) return false;
    const projectId = currentProject.id;
    try {
      const res = await requestDeleteSpriteVariant(projectId, sprite.id, variant);
      const data = await res.json();
      if (!res.ok || data.status !== 'success') throw new Error(data.detail || 'Không thể xoá phiên bản ảnh.');
      if (activeProjectId.current !== projectId) return true;
      setSprites((prev) => data.deleted ? prev.filter((item) => item.id !== sprite.id)
        : prev.map((item) => item.id === sprite.id ? data.sprite : item));
      setSelectedSprite((prev) => prev?.id === sprite.id ? (data.sprite || null) : prev);
      return true;
    } catch (err) {
      alert(err.message || 'Không thể xoá phiên bản ảnh.');
      return false;
    }
  };

  /**
   * Xóa nhân vật Godot khỏi MySQL.
   * @param {number} charId Mã nhân vật
   * @param {string} charName Tên nhân vật
   */
  const handleDeleteCharacter = async (charId, charName) => {
    if (!window.confirm(`Bạn có chắc muốn xóa nhân vật "${charName}" khỏi phòng thử nghiệm không?`)) {
      return;
    }
    try {
      const res = await requestDeleteCharacter(currentProject.id, charId);
      if (!res.ok) throw new Error('Lỗi khi xóa nhân vật');
      setCharacters((prev) => prev.filter((c) => c.id !== charId));
      if (selectedCharacter?.id === charId) setSelectedCharacter(null);
    } catch (err) {
      alert(err.message || 'Lỗi khi xóa nhân vật.');
    }
  };

  /**
   * Xóa bản đồ nền khỏi MySQL.
   */
  const handleDeleteMap = async () => {
    if (!window.confirm('Bạn có chắc muốn xóa bản đồ nền này khỏi cơ sở dữ liệu không?')) {
      return;
    }
    try {
      const res = await requestDeleteMap(currentProject.id);
      if (!res.ok) throw new Error('Lỗi khi xóa bản đồ');
      setMapData(null);
      if (selectedMap) setSelectedMap(null);
    } catch (err) {
      alert(err.message || 'Lỗi khi xóa bản đồ.');
    }
  };

  return { sprites, singleSprites, sheetPacks, characters, mapData, selectedCharIds, setSelectedCharIds, handleDeploySelectedToGodot, loading, error, selectedSprite, setSelectedSprite, selectedCharacter, setSelectedCharacter, selectedMap, setSelectedMap, fetchAllAssets, handleOpenInWorkspace, handleReopenSingleInWorkspace, handleReopenSheetPackInWorkspace, handleOpenInGodot, handleDownloadSprite, handleDeleteSprite, handleDeleteSpriteVariant, handleDeleteCharacter, handleDeleteMap };
}
