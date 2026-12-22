import * as THREE from 'three';
import { OrbitControls } from '/static/vendor/OrbitControls.js';

const EARTH_RADIUS = 2;
const NETWORK_REFRESH_MS = 15000;
const canvas = document.querySelector('#globe-canvas');
const loginView = document.querySelector('#login-view');
const query = new URLSearchParams(window.location.search);
const testMode = query.has('globe_test');

if (canvas && loginView) {
  startGlobe().catch((error) => {
    console.error('[CBELMS Globe]', error);
    canvas.dataset.state = 'error';
    setNetworkStatus('error', '3D 场景启动失败，已保留静态星空背景，登录仍可使用');
  });
}

function ui() {
  return {
    total: document.querySelector('#network-total'),
    hubs: document.querySelector('#network-hubs'),
    routes: document.querySelector('#network-routes'),
    active: document.querySelector('#network-active'),
    status: document.querySelector('#network-status'),
    info: document.querySelector('#network-info'),
    close: document.querySelector('#network-close'),
    type: document.querySelector('#network-type'),
    name: document.querySelector('#network-name'),
    region: document.querySelector('#network-region'),
    description: document.querySelector('#network-description'),
    metrics: document.querySelector('#network-metrics'),
    channels: document.querySelector('#network-channels'),
  };
}

function setNetworkStatus(kind, message) {
  const status = document.querySelector('#network-status');
  if (!status) return;
  status.classList.remove('online', 'error');
  if (kind === 'online') status.classList.add('online');
  if (kind === 'error') status.classList.add('error');
  const text = status.querySelector('span');
  if (text) text.textContent = message;
}

function latLonToVector(lat, lon, radius = EARTH_RADIUS) {
  const phi = THREE.MathUtils.degToRad(lon + 180);
  const theta = THREE.MathUtils.degToRad(90 - lat);
  return new THREE.Vector3(
    -radius * Math.cos(phi) * Math.sin(theta),
    radius * Math.cos(theta),
    radius * Math.sin(phi) * Math.sin(theta),
  );
}

function radialTexture(stops) {
  const textureCanvas = document.createElement('canvas');
  textureCanvas.width = 256;
  textureCanvas.height = 256;
  const context = textureCanvas.getContext('2d');
  const gradient = context.createRadialGradient(128, 128, 0, 128, 128, 128);
  stops.forEach(([offset, color]) => gradient.addColorStop(offset, color));
  context.fillStyle = gradient;
  context.fillRect(0, 0, 256, 256);
  const texture = new THREE.CanvasTexture(textureCanvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function disposeObject(object) {
  object.traverse((child) => {
    if (child.geometry) child.geometry.dispose();
    if (child.material) {
      const materials = Array.isArray(child.material) ? child.material : [child.material];
      materials.forEach((material) => material.dispose());
    }
  });
}

async function startGlobe() {
  const elements = ui();
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const coarsePointer = window.matchMedia('(pointer: coarse)').matches;
  const state = {
    visible: true,
    selected: null,
    pickables: [],
    routes: [],
    hubs: [],
    signature: '',
    network: null,
    renderedFrames: 0,
    pixelRatio: Math.min(window.devicePixelRatio || 1, coarsePointer ? 1.25 : 1.75),
  };

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: !coarsePointer,
      alpha: false,
      powerPreference: 'high-performance',
    });
  } catch (error) {
    throw new Error(`WebGL 不可用：${error.message}`);
  }
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  renderer.setPixelRatio(state.pixelRatio);
  renderer.setClearColor(0x01050a, 1);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x01050a, 0.0035);
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 160);
  const world = new THREE.Group();
  scene.add(world);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.06;
  controls.enablePan = false;
  controls.minDistance = 2.75;
  controls.maxDistance = 9.5;
  controls.minPolarAngle = Math.PI * 0.06;
  controls.maxPolarAngle = Math.PI * 0.94;
  controls.rotateSpeed = coarsePointer ? 0.55 : 0.42;
  controls.zoomSpeed = 0.75;
  controls.autoRotate = !reducedMotion;
  controls.autoRotateSpeed = 0.24;
  if (testMode) controls.autoRotate = false;

  // 光照：太阳方向光负责地球明暗，半球光保留暗部轮廓。
  const sun = new THREE.DirectionalLight(0xffffff, 2.9);
  sun.position.copy(latLonToVector(18, 96, 10));
  scene.add(sun);
  scene.add(new THREE.HemisphereLight(0x8fd0ff, 0x02050a, 0.42));

  // 星空：两层点云形成远景与亮星层次。
  const starLayers = [
    createStars(coarsePointer ? 2200 : 4200, 0.16, 0.9, 38, 70),
    createStars(coarsePointer ? 180 : 320, 0.48, 1, 30, 52),
  ];
  starLayers.forEach((layer) => scene.add(layer));

  // 地球使用真实大陆贴图、法线和海洋高光贴图。
  const segments = coarsePointer ? 72 : 128;
  const earth = new THREE.Mesh(
    new THREE.SphereGeometry(EARTH_RADIUS, segments, segments / 2),
    new THREE.MeshPhongMaterial({
      color: 0x1c5f86,
      specular: 0x31526b,
      shininess: 22,
    }),
  );
  earth.name = 'earth';
  world.add(earth);

  const textureLoader = new THREE.TextureLoader();
  const maxAnisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  textureLoader.load('/static/textures/earth_atmos_2048.jpg', (texture) => {
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.anisotropy = maxAnisotropy;
    earth.material.map = texture;
    earth.material.color.set(0xffffff);
    earth.material.needsUpdate = true;
  });
  textureLoader.load('/static/textures/earth_normal_2048.jpg', (texture) => {
    texture.anisotropy = maxAnisotropy;
    earth.material.normalMap = texture;
    earth.material.normalScale.set(0.75, 0.75);
    earth.material.needsUpdate = true;
  });
  textureLoader.load('/static/textures/earth_specular_2048.jpg', (texture) => {
    texture.anisotropy = maxAnisotropy;
    earth.material.specularMap = texture;
    earth.material.needsUpdate = true;
  });

  const clouds = new THREE.Mesh(
    new THREE.SphereGeometry(EARTH_RADIUS * 1.012, segments, segments / 2),
    new THREE.MeshPhongMaterial({
      color: 0xffffff,
      transparent: true,
      opacity: 0.82,
      depthWrite: false,
    }),
  );
  textureLoader.load('/static/textures/earth_clouds_1024.png', (texture) => {
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.anisotropy = maxAnisotropy;
    clouds.material.map = texture;
    clouds.material.alphaMap = texture;
    clouds.material.needsUpdate = true;
  });
  world.add(clouds);

  // 大气散射层与外发光。
  const atmosphere = new THREE.Mesh(
    new THREE.SphereGeometry(EARTH_RADIUS * 1.055, segments, segments / 2),
    new THREE.ShaderMaterial({
      vertexShader: `
        varying vec3 vNormal;
        void main() {
          vNormal = normalize(normalMatrix * normal);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        varying vec3 vNormal;
        void main() {
          float intensity = pow(max(0.0, 0.74 - dot(vNormal, vec3(0.0, 0.0, 1.0))), 2.6);
          gl_FragColor = vec4(0.20, 0.58, 1.0, 1.0) * intensity * 1.55;
        }
      `,
      blending: THREE.AdditiveBlending,
      side: THREE.BackSide,
      transparent: true,
      depthWrite: false,
    }),
  );
  world.add(atmosphere);

  const planetGlow = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: radialTexture([
        [0, 'rgba(40,120,255,0)'],
        [0.58, 'rgba(40,120,255,0)'],
        [0.74, 'rgba(60,150,255,0.32)'],
        [0.86, 'rgba(40,120,255,0.10)'],
        [1, 'rgba(20,80,255,0)'],
      ]),
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      transparent: true,
      opacity: 0.9,
    }),
  );
  planetGlow.scale.setScalar(EARTH_RADIUS * 2.75);
  planetGlow.position.z = -0.25;
  world.add(planetGlow);

  const networkGroup = new THREE.Group();
  networkGroup.name = 'logistics-network';
  world.add(networkGroup);
  const hubGlowTexture = radialTexture([
    [0, 'rgba(255,255,255,1)'],
    [0.16, 'rgba(255,255,255,0.75)'],
    [0.45, 'rgba(255,255,255,0.16)'],
    [1, 'rgba(255,255,255,0)'],
  ]);

  function createStars(count, size, opacity, near, far) {
    const geometry = new THREE.BufferGeometry();
    const positions = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);
    const palette = [
      new THREE.Color(0xffffff),
      new THREE.Color(0xbfd9ff),
      new THREE.Color(0xffe7c4),
      new THREE.Color(0x9fe9ff),
    ];
    for (let index = 0; index < count; index += 1) {
      const direction = randomUnitVector();
      const radius = near + Math.random() * (far - near);
      positions[index * 3] = direction.x * radius;
      positions[index * 3 + 1] = direction.y * radius;
      positions[index * 3 + 2] = direction.z * radius;
      const color = palette[Math.floor(Math.random() * palette.length)];
      const brightness = 0.45 + Math.random() * 0.55;
      colors[index * 3] = color.r * brightness;
      colors[index * 3 + 1] = color.g * brightness;
      colors[index * 3 + 2] = color.b * brightness;
    }
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    return new THREE.Points(
      geometry,
      new THREE.PointsMaterial({
        size,
        vertexColors: true,
        transparent: true,
        opacity,
        depthWrite: false,
        sizeAttenuation: true,
      }),
    );
  }

  function randomUnitVector() {
    const u = Math.random();
    const v = Math.random();
    const theta = 2 * Math.PI * u;
    const phi = Math.acos(2 * v - 1);
    return new THREE.Vector3(
      Math.sin(phi) * Math.cos(theta),
      Math.cos(phi),
      Math.sin(phi) * Math.sin(theta),
    );
  }

  function layoutScene(initial = false) {
    const width = loginView.clientWidth || window.innerWidth;
    const height = loginView.clientHeight || window.innerHeight;
    const mobile = width <= 850;
    const nextPosition = mobile
      ? new THREE.Vector3(0, 1.05, 0)
      : new THREE.Vector3(0, -0.12, 0);
    if (initial) {
      world.position.copy(nextPosition);
      controls.target.copy(nextPosition);
      camera.position.copy(nextPosition).add(latLonToVector(27, 104, mobile ? 6.4 : 5.35));
    } else {
      const delta = nextPosition.clone().sub(world.position);
      camera.position.add(delta);
      world.position.copy(nextPosition);
      controls.target.copy(nextPosition);
    }
    camera.fov = mobile ? 50 : 42;
    camera.aspect = width / Math.max(height, 1);
    if (mobile) {
      camera.clearViewOffset();
    } else {
      // 桌面端把场景中心向左偏移，为右侧登录卡片留出独立操作区域。
      camera.setViewOffset(width, height, width * 0.13, 0, width, height);
    }
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
    controls.update();
  }

  function createHub(hub, index) {
    const normal = latLonToVector(hub.lat, hub.lon).normalize();
    const surface = normal.clone().multiplyScalar(EARTH_RADIUS * 1.004);
    const size = 0.045 + Math.sqrt(hub.order_count) * 0.021;
    const color = hub.type === 'origin' ? 0xffb35c : 0x62e6ff;
    const group = new THREE.Group();
    group.position.copy(surface);
    group.userData = { kind: 'hub', data: hub, index, normal, size, baseScale: 1 };

    const core = new THREE.Mesh(
      new THREE.SphereGeometry(size, 20, 20),
      new THREE.MeshBasicMaterial({ color: 0xffffff }),
    );
    core.position.copy(normal).multiplyScalar(size * 0.55);
    group.add(core);

    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(size * 1.9, size * 0.13, 10, 48),
      new THREE.MeshBasicMaterial({
        color,
        transparent: true,
        opacity: 0.95,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    ring.position.copy(normal).multiplyScalar(size * 0.25);
    ring.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), normal);
    group.add(ring);

    const pulse = ring.clone();
    pulse.material = ring.material.clone();
    pulse.material.opacity = 0.5;
    group.add(pulse);

    const beamHeight = 0.12 + size * 3.2;
    const beam = new THREE.Mesh(
      new THREE.CylinderGeometry(size * 0.06, size * 0.16, beamHeight, 10, 1, true),
      new THREE.MeshBasicMaterial({
        color,
        transparent: true,
        opacity: 0.34,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
        side: THREE.DoubleSide,
      }),
    );
    beam.position.copy(normal).multiplyScalar(beamHeight / 2);
    beam.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), normal);
    group.add(beam);

    const halo = new THREE.Sprite(
      new THREE.SpriteMaterial({
        map: hubGlowTexture,
        color,
        transparent: true,
        opacity: 0.9,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    halo.position.copy(normal).multiplyScalar(size * 0.7);
    halo.scale.setScalar(size * 9);
    group.add(halo);

    const pick = new THREE.Mesh(
      new THREE.SphereGeometry(Math.max(0.15, size * 3.4), 12, 12),
      new THREE.MeshBasicMaterial({
        transparent: true,
        opacity: 0,
        depthWrite: false,
      }),
    );
    pick.position.copy(normal).multiplyScalar(size * 0.5);
    pick.userData = { kind: 'hub', data: hub };
    group.add(pick);

    group.userData.pulse = pulse;
    group.userData.ring = ring;
    group.userData.halo = halo;
    group.userData.phase = index * 0.9;
    state.pickables.push(pick);
    networkGroup.add(group);
    return group;
  }

  function routeColor(route, index) {
    if (route.exception_count > 0) return 0xff9a4d;
    if (route.in_transit_count > 0) return 0x62e6ff;
    return [0x4aa8ff, 0x8a7dff, 0x58f0c7][index % 3];
  }

  function createRoute(route, index, hubPositions) {
    const start = hubPositions.get(route.origin_id);
    const end = hubPositions.get(route.destination_id);
    if (!start || !end) return null;
    const distance = start.distanceTo(end);
    const height = 0.22 + distance * 0.43;
    let midpoint = start.clone().add(end);
    if (midpoint.lengthSq() < 0.0001) {
      midpoint = start.clone().cross(new THREE.Vector3(0, 1, 0));
    }
    midpoint.normalize().multiplyScalar(EARTH_RADIUS + height);
    const curve = new THREE.QuadraticBezierCurve3(start, midpoint, end);
    const radius = 0.006 + Math.sqrt(route.order_count) * 0.0048;
    const color = routeColor(route, index);
    const tubularSegments = coarsePointer ? 56 : 96;
    const group = new THREE.Group();
    group.userData = { kind: 'route', data: route, curve, packets: [], radius };

    const core = new THREE.Mesh(
      new THREE.TubeGeometry(curve, tubularSegments, radius, 8, false),
      new THREE.MeshBasicMaterial({
        color,
        transparent: true,
        opacity: 0.86,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    group.add(core);

    const glow = new THREE.Mesh(
      new THREE.TubeGeometry(curve, tubularSegments, radius * 3.2, 8, false),
      new THREE.MeshBasicMaterial({
        color,
        transparent: true,
        opacity: 0.13,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    group.add(glow);

    const pick = new THREE.Mesh(
      new THREE.TubeGeometry(curve, 48, Math.max(0.035, radius * 5), 6, false),
      new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }),
    );
    pick.userData = { kind: 'route', data: route };
    group.add(pick);
    state.pickables.push(pick);

    const packetCount = Math.min(6, 1 + Math.floor(route.order_count / 2));
    for (let packetIndex = 0; packetIndex < packetCount; packetIndex += 1) {
      const packet = new THREE.Mesh(
        new THREE.SphereGeometry(Math.max(0.014, radius * 2.1), 10, 10),
        new THREE.MeshBasicMaterial({ color: 0xffffff }),
      );
      const halo = new THREE.Sprite(
        new THREE.SpriteMaterial({
          map: hubGlowTexture,
          color,
          transparent: true,
          opacity: 0.95,
          blending: THREE.AdditiveBlending,
          depthWrite: false,
        }),
      );
      halo.scale.setScalar(Math.max(0.09, radius * 14));
      packet.add(halo);
      group.add(packet);
      group.userData.packets.push({
        mesh: packet,
        offset: packetIndex / packetCount + Math.random() * 0.08,
        speed: 0.045 + route.order_count * 0.011 + packetIndex * 0.004,
      });
    }
    group.userData.core = core;
    group.userData.glow = glow;
    networkGroup.add(group);
    return group;
  }

  function rebuildNetwork(network) {
    state.network = network;
    state.pickables = [];
    state.hubs = [];
    state.routes = [];
    disposeObject(networkGroup);
    networkGroup.clear();
    const hubPositions = new Map();
    network.hubs.forEach((hub, index) => {
      const hubGroup = createHub(hub, index);
      state.hubs.push(hubGroup);
      hubPositions.set(hub.id, hubGroup.position.clone());
    });
    network.routes.forEach((route, index) => {
      const routeGroup = createRoute(route, index, hubPositions);
      if (routeGroup) state.routes.push(routeGroup);
    });
    updateSummary(network.summary);
    if (state.selected) {
      const current = [...state.hubs, ...state.routes].find(
        (object) => object.userData.data.id === state.selected,
      );
      if (current) showInfo(current.userData.data, current.userData.kind);
      else clearSelection();
    }
    canvas.dataset.networkHubs = String(network.hubs.length);
    canvas.dataset.networkRoutes = String(network.routes.length);
    canvas.dataset.pickables = String(state.pickables.length);
  }

  function updateSummary(summary) {
    if (elements.total) elements.total.textContent = summary.total_orders;
    if (elements.hubs) elements.hubs.textContent = summary.hub_count;
    if (elements.routes) elements.routes.textContent = summary.route_count;
    if (elements.active) elements.active.textContent = summary.active_orders;
  }

  function metric(label, value) {
    const wrapper = document.createElement('div');
    const term = document.createElement('dt');
    const detail = document.createElement('dd');
    term.textContent = label;
    detail.textContent = String(value);
    wrapper.append(term, detail);
    return wrapper;
  }

  function showInfo(data, kind) {
    state.selected = data.id;
    elements.info.hidden = false;
    elements.type.textContent = kind === 'hub' ? '物流枢纽' : '运输线路';
    elements.name.textContent = kind === 'hub'
      ? data.name
      : `${data.origin_name} → ${data.destination_name}`;
    elements.region.textContent = kind === 'hub' ? data.region : `目的国 ${data.dest_country}`;
    elements.description.textContent = data.description;
    elements.metrics.replaceChildren(
      metric('订单', data.order_count),
      metric('流转中', data.active_count),
      metric('在途', data.in_transit_count),
      metric('已签收', data.delivered_count),
      metric('异常', data.exception_count),
      metric(kind === 'hub' ? '线路' : '运单', kind === 'hub' ? data.route_count : data.waybill_count),
    );
    elements.channels.textContent = kind === 'route' && data.channels.length
      ? `使用渠道：${data.channels.join('、')}`
      : '';
  }

  function clearSelection() {
    state.selected = null;
    elements.info.hidden = true;
  }

  async function refreshNetwork() {
    try {
      const response = await fetch('/api/public/network', { cache: 'no-store' });
      const network = await response.json();
      if (!response.ok) throw new Error(network.error || `HTTP ${response.status}`);
      const signature = JSON.stringify({
        summary: network.summary,
        hubs: network.hubs.map((hub) => [hub.id, hub.order_count, hub.active_count]),
        routes: network.routes.map((route) => [route.id, route.order_count, route.active_count]),
      });
      if (signature !== state.signature) {
        state.signature = signature;
        rebuildNetwork(network);
      } else {
        state.network = network;
        updateSummary(network.summary);
      }
      const time = new Date(network.generated_at).toLocaleTimeString('zh-CN', { hour12: false });
      setNetworkStatus('online', `订单网络已同步 · ${time}`);
      canvas.dataset.networkState = 'ready';
    } catch (error) {
      console.error('[CBELMS Network]', error);
      setNetworkStatus('error', '订单网络同步失败，稍后自动重试');
      canvas.dataset.networkState = 'error';
    }
  }

  // 点击拾取：拖动超过 6 像素视为旋转，不触发信息面板。
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const pointerDown = { x: 0, y: 0, time: 0 };
  let resumeRotationTimer = null;

  function setPointer(event) {
    const rect = canvas.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
  }

  function pick(event) {
    setPointer(event);
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects([...state.pickables, earth], false);
    if (!hits.length || hits[0].object === earth) return null;
    return hits[0].object.userData;
  }

  canvas.addEventListener('pointerdown', (event) => {
    pointerDown.x = event.clientX;
    pointerDown.y = event.clientY;
    pointerDown.time = performance.now();
  });
  canvas.addEventListener('pointerup', (event) => {
    const moved = Math.hypot(event.clientX - pointerDown.x, event.clientY - pointerDown.y);
    if (moved > 6 || performance.now() - pointerDown.time > 450) return;
    const selected = pick(event);
    if (!selected) {
      clearSelection();
      return;
    }
    showInfo(selected.data, selected.kind);
  });
  let hoverTimer = 0;
  canvas.addEventListener('pointermove', (event) => {
    if (event.buttons || coarsePointer) return;
    const now = performance.now();
    if (now - hoverTimer < 70) return;
    hoverTimer = now;
    canvas.classList.toggle('is-pickable', Boolean(pick(event)));
  });
  elements.close?.addEventListener('click', clearSelection);

  controls.addEventListener('start', () => {
    controls.autoRotate = false;
    if (resumeRotationTimer) clearTimeout(resumeRotationTimer);
  });
  controls.addEventListener('end', () => {
    if (reducedMotion) return;
    resumeRotationTimer = setTimeout(() => { controls.autoRotate = true; }, 9000);
  });

  // 登录视图显示时渲染；进入业务工作台后暂停，节省 GPU。
  const visibilityObserver = new MutationObserver(() => {
    state.visible = !loginView.hidden;
    controls.enabled = state.visible;
    if (state.visible) {
      layoutScene();
      refreshNetwork();
    }
  });
  visibilityObserver.observe(loginView, { attributes: true, attributeFilter: ['hidden'] });

  window.addEventListener('resize', () => {
    if (state.visible) layoutScene();
  });
  canvas.addEventListener('webglcontextlost', (event) => {
    event.preventDefault();
    setNetworkStatus('error', '图形设备暂时不可用，正在等待恢复');
  });
  canvas.addEventListener('webglcontextrestored', () => {
    setNetworkStatus('online', '图形设备已恢复');
  });

  layoutScene(true);
  await refreshNetwork();
  canvas.dataset.state = 'ready';

  const clock = new THREE.Clock();
  let qualityFrames = 0;
  let qualityElapsed = 0;

  function animate() {
    requestAnimationFrame(animate);
    if (!state.visible || document.hidden) {
      clock.getDelta();
      return;
    }
    const delta = Math.min(clock.getDelta(), 0.05);
    const elapsed = clock.elapsedTime;
    clouds.rotation.y += delta * 0.006;
    starLayers[0].rotation.y -= delta * 0.0012;
    starLayers[1].rotation.y -= delta * 0.0007;

    state.hubs.forEach((hub) => {
      const { pulse, halo, phase, data } = hub.userData;
      const pulseValue = (Math.sin(elapsed * 2.2 + phase) + 1) / 2;
      pulse.scale.setScalar(1 + pulseValue * 1.25);
      pulse.material.opacity = 0.5 - pulseValue * 0.38;
      halo.material.opacity = 0.62 + pulseValue * 0.3;
      const selectedScale = state.selected === data.id ? 1.32 : 1;
      hub.scale.lerp(new THREE.Vector3(selectedScale, selectedScale, selectedScale), 0.12);
    });
    state.routes.forEach((route) => {
      const { packets, curve, data, core, glow } = route.userData;
      packets.forEach((packet) => {
        const progress = (elapsed * packet.speed + packet.offset) % 1;
        packet.mesh.position.copy(curve.getPoint(progress));
      });
      const selected = state.selected === data.id;
      core.material.opacity = selected ? 1 : 0.82;
      glow.material.opacity = selected ? 0.34 : 0.13;
    });

    controls.update();
    renderer.render(scene, camera);
    state.renderedFrames += 1;
    canvas.dataset.renderedFrames = String(state.renderedFrames);
    if (testMode && state.renderedFrames === 30) {
      canvas.dataset.state = 'complete';
    }

    // 自适应画质：持续低于约 34 FPS 时降低像素比。
    qualityFrames += 1;
    qualityElapsed += delta;
    if (qualityFrames >= 90) {
      const fps = qualityFrames / qualityElapsed;
      if (fps < 34 && state.pixelRatio > 1) {
        state.pixelRatio = Math.max(1, state.pixelRatio - 0.25);
        renderer.setPixelRatio(state.pixelRatio);
        layoutScene();
      }
      canvas.dataset.fps = fps.toFixed(1);
      canvas.dataset.pixelRatio = state.pixelRatio.toFixed(2);
      qualityFrames = 0;
      qualityElapsed = 0;
    }
  }
  animate();

  setInterval(() => {
    if (state.visible) refreshNetwork();
  }, NETWORK_REFRESH_MS);

  window.__cbelmsGlobe = {
    refreshNetwork,
    getState: () => ({
      state: canvas.dataset.state,
      networkState: canvas.dataset.networkState,
      hubs: state.hubs.length,
      routes: state.routes.length,
      pickables: state.pickables.length,
      renderedFrames: state.renderedFrames,
      pixelRatio: state.pixelRatio,
    }),
    getView: () => ({
      distance: camera.position.distanceTo(controls.target),
      azimuth: controls.getAzimuthalAngle(),
      polar: controls.getPolarAngle(),
      camera: camera.position.toArray(),
      target: controls.target.toArray(),
    }),
    getScreenPoint,
    selectRoute: (routeId) => {
      const route = state.routes.find((item) => item.userData.data.id === routeId);
      if (route) showInfo(route.userData.data, 'route');
      return Boolean(route);
    },
    selectHub: (hubId) => {
      const hub = state.hubs.find((item) => item.userData.data.id === hubId);
      if (hub) showInfo(hub.userData.data, 'hub');
      return Boolean(hub);
    },
    simulateClick,
  };

  function simulateClick(objectId) {
    const hub = state.hubs.find((item) => item.userData.data.id === objectId);
    const route = state.routes.find((item) => item.userData.data.id === objectId);
    let worldPosition;
    if (hub) {
      const pickObject = state.pickables.find(
        (item) => item.userData.kind === 'hub' && item.userData.data.id === objectId,
      );
      worldPosition = pickObject.getWorldPosition(new THREE.Vector3());
    } else if (route) {
      worldPosition = route.userData.curve.getPoint(0.5);
      world.updateMatrixWorld(true);
      worldPosition = world.localToWorld(worldPosition);
    } else {
      return false;
    }
    const projected = worldPosition.project(camera);
    const rect = canvas.getBoundingClientRect();
    const clientX = rect.left + ((projected.x + 1) / 2) * rect.width;
    const clientY = rect.top + ((1 - projected.y) / 2) * rect.height;
    const eventInit = { clientX, clientY, bubbles: true, pointerId: 1, pointerType: 'mouse' };
    canvas.dispatchEvent(new PointerEvent('pointerdown', eventInit));
    canvas.dispatchEvent(new PointerEvent('pointerup', eventInit));
    canvas.dataset.clicked = objectId;
    return true;
  }

  function getScreenPoint(objectId) {
    const hub = state.hubs.find((item) => item.userData.data.id === objectId);
    const route = state.routes.find((item) => item.userData.data.id === objectId);
    let worldPosition;
    if (hub) {
      const pickObject = state.pickables.find(
        (item) => item.userData.kind === 'hub' && item.userData.data.id === objectId,
      );
      worldPosition = pickObject.getWorldPosition(new THREE.Vector3());
    } else if (route) {
      worldPosition = route.userData.curve.getPoint(0.5);
      world.updateMatrixWorld(true);
      worldPosition = world.localToWorld(worldPosition);
    } else {
      return null;
    }
    const projected = worldPosition.project(camera);
    const rect = canvas.getBoundingClientRect();
    return {
      x: rect.left + ((projected.x + 1) / 2) * rect.width,
      y: rect.top + ((1 - projected.y) / 2) * rect.height,
      depth: projected.z,
    };
  }
}
