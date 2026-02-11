import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Canvas as FabricCanvas, Rect, Circle, Triangle, Textbox, Line, Path, FabricImage } from 'fabric';
import { jsPDF } from 'jspdf';
import { presentationsAPI } from '../api/presentations';
import { authAPI } from '../api/auth';
import './PresentationBuilder.css';

const CANVAS_WIDTH = 960;
const CANVAS_HEIGHT = 540;

const DEFAULT_SLIDE = () => ({ objects: [], background: '#ffffff' });

function PresentationBuilder() {
  const { id } = useParams();
  const navigate = useNavigate();
  const canvasRef = useRef(null);
  const canvasElRef = useRef(null);
  const fileInputRef = useRef(null);
  const saveTimeoutRef = useRef(null);
  const isLoadingSlideRef = useRef(false);

  const [presentation, setPresentation] = useState(null);
  const [slides, setSlides] = useState([DEFAULT_SLIDE()]);
  const [currentSlideIndex, setCurrentSlideIndex] = useState(0);
  const [activeTool, setActiveTool] = useState('select');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [title, setTitle] = useState('Без названия');
  const [readOnly, setReadOnly] = useState(false);

  // Object properties
  const [fillColor, setFillColor] = useState('#007aff');
  const [strokeColor, setStrokeColor] = useState('#000000');
  const [fontSize, setFontSize] = useState(24);

  // Slide thumbnails
  const [thumbnails, setThumbnails] = useState([]);

  const currentUser = authAPI.getUser();
  const isOwner = presentation && currentUser && presentation.user_id === currentUser.id;
  const isAdmin = currentUser?.role === 'admin' || currentUser?.role === 'super_admin';

  // Initialize canvas — wait until loading is done so canvas element is in DOM
  useEffect(() => {
    if (loading) return;
    if (canvasElRef.current && !canvasRef.current) {
      const canvas = new FabricCanvas(canvasElRef.current, {
        width: CANVAS_WIDTH,
        height: CANVAS_HEIGHT,
        backgroundColor: '#ffffff',
        selection: true,
      });
      canvasRef.current = canvas;
    }

    return () => {
      if (canvasRef.current) {
        canvasRef.current.dispose();
        canvasRef.current = null;
      }
    };
  }, [loading]);

  // Toggle selection when readOnly changes (no canvas re-creation)
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.selection = !readOnly;
    canvas.forEachObject(obj => { obj.selectable = !readOnly; obj.evented = !readOnly; });
    canvas.discardActiveObject();
    canvas.renderAll();
  }, [readOnly]);

  // Load presentation data
  useEffect(() => {
    const load = async () => {
      if (!id || id === 'new') {
        // New presentation — create on server
        try {
          const pres = await presentationsAPI.create();
          setPresentation(pres);
          setTitle(pres.title);
          const initialSlides = pres.slides_data?.length > 0 ? pres.slides_data : [DEFAULT_SLIDE()];
          setSlides(initialSlides);
          navigate(`/tools/presentations/${pres.id}`, { replace: true });
        } catch (err) {
          console.error('Error creating presentation:', err);
        }
        setLoading(false);
        return;
      }

      try {
        const pres = await presentationsAPI.get(id);
        setPresentation(pres);
        setTitle(pres.title);

        // Set readOnly BEFORE slides so canvas never flickers as editable
        const user = authAPI.getUser();
        if (pres.user_id !== user?.id) {
          setReadOnly(true);
        }

        const loadedSlides = pres.slides_data?.length > 0 ? pres.slides_data : [DEFAULT_SLIDE()];
        setSlides(loadedSlides);
      } catch (err) {
        console.error('Error loading presentation:', err);
        navigate('/tools/presentations');
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [id]);

  // Load current slide onto canvas when slide index changes or initial load completes
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || loading) return;

    const slideData = slides[currentSlideIndex];
    if (!slideData) return;

    isLoadingSlideRef.current = true;

    // If slide has fabric JSON objects, load them
    if (slideData.version) {
      // Full fabric JSON (has version key)
      canvas.loadFromJSON(slideData).then(() => {
        canvas.renderAll();
        updateThumbnails();
        isLoadingSlideRef.current = false;
      });
    } else {
      // Simple format with objects array
      canvas.clear();
      canvas.backgroundColor = slideData.background || '#ffffff';
      if (slideData.objects && slideData.objects.length > 0) {
        const json = {
          version: '6.0.0',
          objects: slideData.objects,
          background: slideData.background || '#ffffff',
        };
        canvas.loadFromJSON(json).then(() => {
          canvas.renderAll();
          updateThumbnails();
          isLoadingSlideRef.current = false;
        });
      } else {
        canvas.renderAll();
        updateThumbnails();
        isLoadingSlideRef.current = false;
      }
    }
  }, [currentSlideIndex, loading]);

  // Save current canvas state to slides array
  const saveCurrentSlide = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return slides;

    const json = canvas.toJSON();
    const updated = [...slides];
    updated[currentSlideIndex] = json;
    setSlides(updated);
    return updated;
  }, [slides, currentSlideIndex]);

  // Auto-save to server (debounced)
  const scheduleSave = useCallback((slidesData) => {
    if (!presentation || readOnly) return;
    if (saveTimeoutRef.current) clearTimeout(saveTimeoutRef.current);

    saveTimeoutRef.current = setTimeout(async () => {
      try {
        setSaving(true);
        await presentationsAPI.update(presentation.id, {
          title,
          slides_data: slidesData,
        });
      } catch (err) {
        console.error('Error auto-saving:', err);
      } finally {
        setSaving(false);
      }
    }, 1500);
  }, [presentation, title, readOnly]);

  // Listen for canvas changes to trigger auto-save
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const handleModified = () => {
      if (isLoadingSlideRef.current) return;
      const updated = saveCurrentSlide();
      scheduleSave(updated);
    };

    canvas.on('object:modified', handleModified);
    canvas.on('object:added', handleModified);
    canvas.on('object:removed', handleModified);

    return () => {
      canvas.off('object:modified', handleModified);
      canvas.off('object:added', handleModified);
      canvas.off('object:removed', handleModified);
    };
  }, [saveCurrentSlide, scheduleSave]);

  // Update thumbnails
  const updateThumbnails = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    setThumbnails(prev => {
      const updated = [...prev];
      try {
        updated[currentSlideIndex] = canvas.toDataURL({ format: 'png', multiplier: 0.2 });
      } catch (e) {
        // ignore
      }
      return updated;
    });
  }, [currentSlideIndex]);

  // --- Tool actions ---

  const addText = () => {
    if (readOnly) return;
    const canvas = canvasRef.current;
    if (!canvas) return;

    const text = new Textbox('Текст', {
      left: 100,
      top: 100,
      width: 300,
      fontSize: fontSize,
      fill: '#000000',
      fontFamily: 'Arial',
    });
    canvas.add(text);
    canvas.setActiveObject(text);
    canvas.renderAll();
    setActiveTool('select');
  };

  const addShape = (type) => {
    if (readOnly) return;
    const canvas = canvasRef.current;
    if (!canvas) return;

    let shape;
    const commonProps = { left: 150, top: 150, fill: fillColor, stroke: strokeColor, strokeWidth: 2 };

    switch (type) {
      case 'rect':
        shape = new Rect({ ...commonProps, width: 200, height: 120, rx: 0, ry: 0 });
        break;
      case 'circle':
        shape = new Circle({ ...commonProps, radius: 70 });
        break;
      case 'triangle':
        shape = new Triangle({ ...commonProps, width: 150, height: 130 });
        break;
      case 'line':
        shape = new Line([100, 200, 400, 200], {
          stroke: strokeColor,
          strokeWidth: 3,
          selectable: true,
        });
        break;
      case 'arrow': {
        const arrowPath = 'M 0 0 L 200 0 L 190 -10 M 200 0 L 190 10';
        shape = new Path(arrowPath, {
          left: 150,
          top: 200,
          stroke: strokeColor,
          strokeWidth: 3,
          fill: '',
          selectable: true,
        });
        break;
      }
      default:
        return;
    }

    canvas.add(shape);
    canvas.setActiveObject(shape);
    canvas.renderAll();
    setActiveTool('select');
  };

  const handleImageUpload = async (e) => {
    if (readOnly) return;
    const file = e.target.files?.[0];
    if (!file) return;

    try {
      const result = await presentationsAPI.uploadImage(file);
      const canvas = canvasRef.current;
      if (!canvas) return;

      const imgEl = new Image();
      imgEl.crossOrigin = 'anonymous';
      imgEl.onload = () => {
        const fabricImg = new FabricImage(imgEl, {
          left: 100,
          top: 100,
        });
        // Scale to fit if needed
        const maxDim = 400;
        if (fabricImg.width > maxDim || fabricImg.height > maxDim) {
          const scale = maxDim / Math.max(fabricImg.width, fabricImg.height);
          fabricImg.scale(scale);
        }
        canvas.add(fabricImg);
        canvas.setActiveObject(fabricImg);
        canvas.renderAll();
      };
      imgEl.src = result.url;
    } catch (err) {
      console.error('Error uploading image:', err);
      alert('Ошибка загрузки изображения');
    }

    // Reset file input
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const deleteSelected = () => {
    if (readOnly) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const active = canvas.getActiveObjects();
    if (active.length > 0) {
      active.forEach(obj => canvas.remove(obj));
      canvas.discardActiveObject();
      canvas.renderAll();
    }
  };

  // --- Slide management ---

  const switchSlide = (index) => {
    if (index === currentSlideIndex) return;
    if (!readOnly) saveCurrentSlide();
    setCurrentSlideIndex(index);
  };

  const addSlide = () => {
    if (readOnly) return;
    const updated = saveCurrentSlide();
    const newSlides = [...updated, DEFAULT_SLIDE()];
    setSlides(newSlides);
    setCurrentSlideIndex(newSlides.length - 1);
    scheduleSave(newSlides);
  };

  const duplicateSlide = () => {
    if (readOnly) return;
    const updated = saveCurrentSlide();
    const currentJson = JSON.parse(JSON.stringify(updated[currentSlideIndex]));
    const newSlides = [...updated];
    newSlides.splice(currentSlideIndex + 1, 0, currentJson);
    setSlides(newSlides);
    setCurrentSlideIndex(currentSlideIndex + 1);
    scheduleSave(newSlides);
  };

  const deleteSlide = (index, e) => {
    if (readOnly) return;
    if (e) e.stopPropagation();
    if (slides.length <= 1) return; // Keep at least one slide

    const updated = saveCurrentSlide();
    const newSlides = updated.filter((_, i) => i !== index);
    setSlides(newSlides);

    if (currentSlideIndex >= newSlides.length) {
      setCurrentSlideIndex(newSlides.length - 1);
    } else if (currentSlideIndex > index) {
      setCurrentSlideIndex(currentSlideIndex - 1);
    }
    scheduleSave(newSlides);
  };

  const moveSlide = (fromIndex, direction) => {
    if (readOnly) return;
    const toIndex = fromIndex + direction;
    if (toIndex < 0 || toIndex >= slides.length) return;

    const updated = saveCurrentSlide();
    const newSlides = [...updated];
    [newSlides[fromIndex], newSlides[toIndex]] = [newSlides[toIndex], newSlides[fromIndex]];
    setSlides(newSlides);

    if (currentSlideIndex === fromIndex) setCurrentSlideIndex(toIndex);
    else if (currentSlideIndex === toIndex) setCurrentSlideIndex(fromIndex);
    scheduleSave(newSlides);
  };

  // --- Background color ---

  const setBackground = (color) => {
    if (readOnly) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    canvas.backgroundColor = color;
    canvas.renderAll();
  };

  // --- Save / Export ---

  const handleSave = async () => {
    if (!presentation || readOnly) return;
    const updated = saveCurrentSlide();
    try {
      setSaving(true);
      await presentationsAPI.update(presentation.id, {
        title,
        slides_data: updated,
      });
    } catch (err) {
      console.error('Error saving:', err);
      alert('Ошибка сохранения');
    } finally {
      setSaving(false);
    }
  };

  const handleExportPDF = async () => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    // Save current slide first (only if not read-only)
    const allSlides = readOnly ? slides : saveCurrentSlide();
    const pdf = new jsPDF({ orientation: 'landscape', unit: 'px', format: [CANVAS_WIDTH, CANVAS_HEIGHT] });

    for (let i = 0; i < allSlides.length; i++) {
      if (i > 0) pdf.addPage([CANVAS_WIDTH, CANVAS_HEIGHT], 'landscape');

      // Load slide data onto canvas
      const slideData = allSlides[i];
      if (slideData.version) {
        await canvas.loadFromJSON(slideData);
      } else {
        canvas.clear();
        canvas.backgroundColor = slideData.background || '#ffffff';
        if (slideData.objects?.length > 0) {
          await canvas.loadFromJSON({
            version: '6.0.0',
            objects: slideData.objects,
            background: slideData.background || '#ffffff',
          });
        }
      }
      canvas.renderAll();

      const dataUrl = canvas.toDataURL({ format: 'png', multiplier: 2 });
      pdf.addImage(dataUrl, 'PNG', 0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
    }

    // Reload current slide
    const currentData = allSlides[currentSlideIndex];
    if (currentData.version) {
      await canvas.loadFromJSON(currentData);
    } else {
      canvas.clear();
      canvas.backgroundColor = currentData.background || '#ffffff';
      if (currentData.objects?.length > 0) {
        await canvas.loadFromJSON({
          version: '6.0.0',
          objects: currentData.objects,
          background: currentData.background || '#ffffff',
        });
      }
    }
    canvas.renderAll();

    pdf.save(`${title || 'presentation'}.pdf`);
  };

  // --- Copy to own presentations ---

  const handleCopy = async () => {
    try {
      const pres = await presentationsAPI.create(`${title} (копия)`, slides);
      navigate(`/tools/presentations/${pres.id}`);
    } catch (err) {
      console.error('Error copying presentation:', err);
      alert('Ошибка копирования');
    }
  };

  // --- Admin share toggle ---

  const handleToggleShare = async () => {
    if (!presentation || !isOwner || !isAdmin) return;
    try {
      const updated = await presentationsAPI.toggleShare(presentation.id, !presentation.is_shared);
      setPresentation(prev => ({ ...prev, is_shared: updated.is_shared }));
    } catch (err) {
      console.error('Error toggling share:', err);
    }
  };

  // --- Keyboard shortcuts ---

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;

      if (e.key === 'Delete' || e.key === 'Backspace') {
        if (readOnly) return;
        // Don't delete objects while editing text inside a Textbox
        const canvas = canvasRef.current;
        if (canvas) {
          const active = canvas.getActiveObject();
          if (active && active.isEditing) return;
        }
        e.preventDefault();
        deleteSelected();
      }
      if ((e.ctrlKey || e.metaKey) && e.key === 's') {
        e.preventDefault();
        if (!readOnly) handleSave();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [presentation, title, slides, currentSlideIndex, readOnly]);

  if (loading) {
    return <div className="pres-builder-loading">Загрузка...</div>;
  }

  return (
    <div className="pres-builder">
      {/* Toolbar */}
      <div className={`pres-toolbar ${readOnly ? 'pres-toolbar-readonly' : ''}`}>
        <div className="pres-toolbar-left">
          <button className="pres-toolbar-back" onClick={() => navigate('/tools/presentations')} title="Назад">
            &#8592;
          </button>
          {readOnly ? (
            <span className="pres-title-readonly">{title}</span>
          ) : (
            <input
              className="pres-title-input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              onBlur={handleSave}
              placeholder="Название презентации"
            />
          )}
        </div>

        {readOnly ? (
          <div className="pres-toolbar-tools pres-toolbar-readonly-info">
            <span className="pres-readonly-badge">Только просмотр</span>
          </div>
        ) : (
          <div className="pres-toolbar-tools">
            <button
              className={`pres-tool-btn ${activeTool === 'select' ? 'active' : ''}`}
              onClick={() => setActiveTool('select')}
              title="Выделение"
            >
              &#9754;
            </button>
            <button className="pres-tool-btn" onClick={addText} title="Текст">
              T
            </button>
            <span className="pres-tool-separator" />
            <button className="pres-tool-btn" onClick={() => addShape('rect')} title="Прямоугольник">
              &#9645;
            </button>
            <button className="pres-tool-btn" onClick={() => addShape('circle')} title="Круг">
              &#9711;
            </button>
            <button className="pres-tool-btn" onClick={() => addShape('triangle')} title="Треугольник">
              &#9651;
            </button>
            <button className="pres-tool-btn" onClick={() => addShape('line')} title="Линия">
              &#9472;
            </button>
            <button className="pres-tool-btn" onClick={() => addShape('arrow')} title="Стрелка">
              &#8594;
            </button>
            <span className="pres-tool-separator" />
            <button className="pres-tool-btn" onClick={() => fileInputRef.current?.click()} title="Изображение">
              &#128247;
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              style={{ display: 'none' }}
              onChange={handleImageUpload}
            />
            <span className="pres-tool-separator" />
            <label className="pres-color-label" title="Цвет заливки">
              <span className="pres-color-swatch" style={{ backgroundColor: fillColor }} />
              <input type="color" value={fillColor} onChange={(e) => setFillColor(e.target.value)} />
            </label>
            <label className="pres-color-label" title="Цвет обводки">
              <span className="pres-color-swatch pres-color-swatch-stroke" style={{ borderColor: strokeColor }} />
              <input type="color" value={strokeColor} onChange={(e) => setStrokeColor(e.target.value)} />
            </label>
            <label className="pres-color-label" title="Фон слайда">
              <span className="pres-color-swatch pres-color-swatch-bg" style={{ backgroundColor: canvasRef.current?.backgroundColor || '#ffffff' }} />
              <input type="color" value={canvasRef.current?.backgroundColor || '#ffffff'} onChange={(e) => setBackground(e.target.value)} />
            </label>
            <span className="pres-tool-separator" />
            <select
              className="pres-font-size-select"
              value={fontSize}
              onChange={(e) => setFontSize(Number(e.target.value))}
            >
              {[12, 14, 16, 18, 20, 24, 28, 32, 36, 40, 48, 56, 64, 72].map(s => (
                <option key={s} value={s}>{s}px</option>
              ))}
            </select>
            <span className="pres-tool-separator" />
            <button className="pres-tool-btn" onClick={deleteSelected} title="Удалить выбранное">
              &#128465;
            </button>
          </div>
        )}

        <div className="pres-toolbar-right">
          {readOnly ? (
            <>
              <button className="pres-btn pres-btn-primary" onClick={handleCopy}>
                Копировать к себе
              </button>
              <button className="pres-btn pres-btn-secondary" onClick={handleExportPDF}>
                PDF
              </button>
            </>
          ) : (
            <>
              {isOwner && isAdmin && (
                <button
                  className={`pres-btn ${presentation?.is_shared ? 'pres-btn-shared' : 'pres-btn-secondary'}`}
                  onClick={handleToggleShare}
                >
                  {presentation?.is_shared ? 'Общая \u2713' : 'Поделиться'}
                </button>
              )}
              <span className={`pres-save-status ${saving ? 'saving' : ''}`}>
                {saving ? 'Сохранение...' : 'Сохранено'}
              </span>
              <button className="pres-btn pres-btn-secondary" onClick={handleSave}>
                Сохранить
              </button>
              <button className="pres-btn pres-btn-primary" onClick={handleExportPDF}>
                PDF
              </button>
            </>
          )}
        </div>
      </div>

      {/* Main area */}
      <div className="pres-main">
        {/* Slide panel (left) */}
        <div className="pres-slide-panel">
          {slides.map((_, i) => (
            <div
              key={i}
              className={`pres-slide-thumb ${i === currentSlideIndex ? 'active' : ''}`}
              onClick={() => switchSlide(i)}
            >
              <div className="pres-slide-thumb-number">{i + 1}</div>
              <div className="pres-slide-thumb-preview">
                {thumbnails[i] ? (
                  <img src={thumbnails[i]} alt={`Slide ${i + 1}`} />
                ) : (
                  <div className="pres-slide-thumb-empty" />
                )}
              </div>
              {!readOnly && (
                <div className="pres-slide-thumb-actions">
                  <button onClick={(e) => { e.stopPropagation(); moveSlide(i, -1); }} disabled={i === 0} title="Вверх">&#9650;</button>
                  <button onClick={(e) => { e.stopPropagation(); moveSlide(i, 1); }} disabled={i === slides.length - 1} title="Вниз">&#9660;</button>
                  {slides.length > 1 && (
                    <button onClick={(e) => deleteSlide(i, e)} title="Удалить">&times;</button>
                  )}
                </div>
              )}
            </div>
          ))}
          {!readOnly && (
            <div className="pres-slide-add-row">
              <button className="pres-slide-add-btn" onClick={addSlide} title="Добавить слайд">+</button>
              <button className="pres-slide-add-btn" onClick={duplicateSlide} title="Дублировать слайд">&#10697;</button>
            </div>
          )}
        </div>

        {/* Canvas (center) */}
        <div className="pres-builder-canvas-wrapper">
          <canvas ref={canvasElRef} />
        </div>
      </div>

    </div>
  );
}

export default PresentationBuilder;
