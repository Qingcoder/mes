<template>
  <div class="person-page">
    <div class="head">
      <div>
        <h2>人员管理</h2>
        <p class="sub">维护员工档案、岗位归属与系统账号，按岗位角色配置工单管理、生产报工、物料追溯、设备状态、质量检验等模块的访问权限；人员主数据可供各生产模块调用。</p>
      </div>
      <div class="row">
        <router-link v-if="canCreateRole" class="btn" to="/roles">角色管理</router-link>
        <button v-if="canManage" class="btn primary" type="button" @click="openCreate">新增人员</button>
      <button v-if="canManage" class="btn" type="button" @click="openIntegrity">一致性巡检</button>
      </div>
    </div>

    <FixedModuleNotice module-key="person" />

    <div v-if="!canView" class="msg err">当前账号无人员模块访问权限。</div>
    <template v-else>
      <div v-if="!canManage" class="msg">当前账号仅可查看人员档案，新增、编辑、分配角色与权限需要用户管理或角色权限管理权限。</div>
      <div v-if="personNotice" class="msg ok">{{ personNotice }}</div>
    <div v-if="error" class="msg err">{{ error }}</div>
      <div v-if="loading" class="msg">加载人员档案…</div>

      <div class="person-layout">
        <aside class="tree-panel">
          <div class="panel-title">岗位树</div>
          <PersonOrgTree
            :persons="persons"
            :selected="treeSelected"
            :can-edit="canManage"
            @select="selectTree"
            @edit="openPositionEdit"
          />
        </aside>

        <main class="list-panel">
          <div class="toolbar">
            <input v-model="keyword" placeholder="搜索姓名 / 账号 / 岗位" />
            <input v-model="parentKeyword" placeholder="按上级 / 挂靠人查询" @keyup.enter="reload" />
            <button class="btn" type="button" @click="reload">刷新</button>
          </div>

          <div class="table-scroll medium">
          <table>
            <thead>
              <tr><th>人员</th><th>岗位</th><th>绑定角色</th><th>状态</th><th style="text-align:right">操作</th></tr>
            </thead>
            <tbody>
              <tr v-for="p in filteredPersons" :key="p.username" :title="canManage ? '双击修改权限' : ''" @dblclick="canManage && openAccess(p)">
                <td><b>{{ p.name || p.username }}</b><div class="mini"><CopyField :value="p.username" label="登录账号" /></div></td>
                <td>{{ p.position || '—' }}</td>
                <td>{{ roleName(p.role) }}</td>
                <td><span class="tag" :class="p.status === 'active' ? 'station_done' : 'failed'">{{ p.status === 'active' ? '启用' : '停用' }}</span></td>
                <td style="text-align:right" @dblclick.stop>
                  <button class="btn sm" type="button" @click="openScope(p)">详情</button>
                  <button v-if="canManage" class="btn sm" type="button" @click="openLink(p)">挂靠</button>
                  <button v-if="canManage && p.parentUsername" class="btn sm" type="button" @click="unlink(p)">取消挂靠</button>
                  <button v-if="canManage" class="btn sm" type="button" @click="openRole(p)">改角色</button>
                  <button v-if="canManage" class="btn sm" type="button" @click="openEdit(p)">编辑</button>
                  <button v-if="canManage" class="btn sm" type="button" @click="openQr(p)">二维码</button>
                  <button v-if="canManage" class="btn sm" type="button" :disabled="p.username === 'admin' || p.role === 'admin'" :title="p.username === 'admin' ? '管理员不可停用' : ''" @click="rowToggleStatus(p)">{{ p.status === 'disabled' ? '启用' : '停用' }}</button>
                  <button v-if="canManage" class="btn sm danger" type="button" :disabled="p.username === 'admin' || p.role === 'admin'" :title="p.username === 'admin' ? '管理员不可删除' : '有引用时会被阻断'" @click="rowDelete(p)">删除</button>
                </td>
              </tr>
              <tr v-if="!filteredPersons.length"><td colspan="5" class="empty">暂无人员记录</td></tr>
            </tbody>
          </table>
          </div>
        </main>
      </div>
    </template>

    <div v-if="linkOpen" class="modal-mask" @click.self="linkOpen = false">
      <div class="modal link-modal" role="dialog" aria-modal="true">
        <h3>设置挂靠关系</h3>
        <div class="field"><label>人员</label><b>{{ linkPerson?.name || linkPerson?.username }}（{{ linkPerson?.username }}）</b></div>
        <div class="field">
          <label>上级 / 挂靠人</label>
          <select v-model="linkParent">
            <option value="">不挂靠</option>
            <option v-for="p in linkOptions" :key="p.username" :value="p.username">{{ p.name }}（{{ p.username }}）</option>
          </select>
        </div>
        <p class="hint">选择“不挂靠”可解除当前关系；保存后列表和岗位树数据会同步刷新。</p>
        <div v-if="linkError" class="msg err">{{ linkError }}</div>
        <div class="modal-foot">
          <button class="btn" type="button" @click="linkOpen = false">取消</button>
          <button class="btn primary" type="button" :disabled="linkSaving" @click="saveLink">{{ linkSaving ? '保存中…' : '保存挂靠' }}</button>
        </div>
      </div>
    </div>

    <div v-if="positionEditOpen" class="modal-mask" @click.self="positionEditOpen = false">
      <div class="modal position-modal" role="dialog" aria-modal="true">
        <h3>编辑岗位</h3>
        <div v-if="positionError" class="msg err">{{ positionError }}</div>
        <div class="field"><label>原岗位</label><input :value="positionFrom" disabled /></div>
        <div class="field"><label>新岗位</label><input v-model="positionTo" autofocus @keyup.enter="savePosition" /></div>
        <p class="hint">保存后会更新该岗位下所有人员，角色和权限不变。</p>
        <div class="modal-foot">
          <button class="btn" type="button" @click="positionEditOpen = false">取消</button>
          <button class="btn primary" type="button" :disabled="positionSaving" @click="savePosition">{{ positionSaving ? '保存中…' : '保存岗位' }}</button>
        </div>
      </div>
    </div>

    <div v-if="modal" class="modal-mask" @click.self="modal = ''">
      <div class="modal person-drawer">
        <h3>{{ modalTitle }}</h3>

        <template v-if="modal === 'create' || modal === 'edit'">
          <div class="grid2">
            <div class="field"><label>姓名</label><input v-model="form.name" /></div>
            <div class="field">
              <label>登录用户名</label>
              <input
                id="person-username"
                v-model="form.username"
                name="person_new_username"
                autocomplete="off"
                autocapitalize="none"
                spellcheck="false"
                placeholder="留空自动生成登录账号"
                :disabled="modal === 'edit'"
              />
            </div>
          </div>
          <div class="grid2">
            <div class="field">
              <label>角色</label>
              <button class="role-select" type="button" :disabled="modal === 'edit'" @click="openRoleWindow">
                <span>{{ selectedRoleLabel }}</span><span aria-hidden="true">▾</span>
              </button>
              <span v-if="roleNotice" class="role-notice">{{ roleNotice }}</span>
            </div>
            <div class="field">
              <label>{{ modal === 'create' ? '初始密码' : '密码' }}</label>
              <input
                id="person-password"
                v-model="form.password"
                name="person_new_password"
                type="password"
                autocomplete="new-password"
                :placeholder="modal === 'create' ? '留空自动生成初始密码' : '留空不修改；填写则重置密码'"
              />
            </div>
          </div>
          <div class="account-clear-row">
            <button class="link" type="button" @click="clearAccountFields">清空账号与密码</button>
            <span>账号与密码留空时由系统自动生成合理编码。</span>
          </div>
          <div class="grid2">
            <div class="field"><label>岗位</label><input v-model="form.position" /></div>
            <div class="field">
              <label>上级 / 挂靠人</label>
              <select v-model="form.parentUsername">
                <option value="">不挂靠</option>
                <option v-for="p in parentOptions" :key="p.username" :value="p.username">{{ p.name }}（{{ p.username }}）</option>
              </select>
            </div>
          </div>
          <div class="grid2">
            <div class="field"><label>状态</label><select v-model="form.status"><option value="active">启用</option><option value="disabled">停用</option></select></div>
          </div>
          <div class="relation-block">
            <div class="section-head"><b>关联对象</b><span class="mini">与其他模块自动同步</span></div>
            <div class="relation-grid">
              <div v-for="group in relationGroups" :key="group.key" class="relation-card">
                <div class="relation-head">
                  <b>{{ group.label }}</b>
                  <span>已选 {{ (form[group.key] || []).length }}/{{ group.items.length }}</span>
                </div>
                <div class="relation-actions">
                  <button type="button" @click="toggleAllRelations(group, true)">全选</button>
                  <button type="button" @click="toggleAllRelations(group, false)">清空</button>
                </div>
                <div class="relation-items">
                  <label v-for="item in group.items" :key="group.key + item.code" :class="{ active: relationSelected(group.key, item.code) }">
                    <input
                      type="checkbox"
                      :checked="relationSelected(group.key, item.code)"
                      @change="toggleRelation(group.key, item.code, ($event.target as HTMLInputElement).checked)"
                    />
                    <span>{{ item.name || item.code }}（{{ item.code }}）</span>
                  </label>
                  <span v-if="!group.items.length" class="mini">暂无可选项</span>
                </div>
              </div>
            </div>
          </div>
          <div class="field"><label>备注</label><textarea v-model="form.notes" rows="2" /></div>
          <div class="field"><label>按角色权限展示的路由入口</label><ModuleAccessTree :permissions="rolePermissions" /></div>
          <div v-if="formError" class="msg err">{{ formError }}</div>
          <div class="modal-foot"><button class="btn" type="button" @click="modal = ''">取消</button><button class="btn primary" type="button" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存' }}</button></div>
        </template>

        <template v-else-if="modal === 'access'">
          <div class="access-head">
            <span class="access-avatar">{{ (accessPerson?.name || accessPerson?.username || '用')[0] }}</span>
            <div>
              <b>{{ accessPerson?.name || accessPerson?.username }}</b>
              <small class="mono">{{ accessPerson?.username }}</small>
            </div>
            <span class="access-role">当前角色 {{ roleName(accessPerson?.role) }}</span>
          </div>
          <p class="access-note">角色带来的权限为「继承」，始终保留且不可在此取消；仅「单独授权」项可勾选调整。清空单独授权可恢复为仅跟随角色。</p>
          <div v-for="group in groupedAllPerms" :key="group.name" class="perm-group-block">
            <b>{{ group.name }}</b>
            <div class="perm-grid">
              <div
                v-for="item in group.items"
                :key="item.code"
                class="perm-grid-item"
                :class="{
                  muted: !canAssignPerm(item.code) || childLocked(item),
                  inherited: inheritedLock(item.code),
                  single: permStatus(item.code, accessRolePerms, accessPermissions) === '单独授权',
                }"
              >
                <label>
                  <input
                    type="checkbox"
                    :checked="accessPermissions.includes(item.code)"
                    :disabled="inheritedLock(item.code) || childLocked(item) || !canAssignPerm(item.code)"
                    @change="togglePermission(item, $event)"
                  />
                  {{ item.name }}
                </label>
                <span class="perm-tag" :class="permStatus(item.code, accessRolePerms, accessPermissions)">
                  {{ permStatus(item.code, accessRolePerms, accessPermissions) }}
                </span>
              </div>
            </div>
          </div>
          <div v-if="!groupedAllPerms.length" class="msg err">权限目录加载失败。</div>
          <div v-if="permissionError" class="msg err">{{ permissionError }}</div>
          <div class="modal-foot">
            <button class="btn" type="button" :disabled="permissionSaving" @click="resetAccessPermissions">恢复跟随角色</button>
            <button class="btn" type="button" @click="modal = ''">取消</button>
            <button class="btn primary" type="button" :disabled="permissionSaving" @click="saveAccessPermissions">{{ permissionSaving ? '保存中…' : '保存权限' }}</button>
          </div>
        </template>
      </div>
    </div>

    <div v-if="detailOpen" class="modal-mask detail-mask" @click.self="detailOpen = false">
      <div class="modal detail-modal" role="dialog" aria-modal="true">
        <h3>{{ detailModule?.name || '模块' }} · 子权限详情</h3>
        <p class="hint">只显示当前账号已持有、且属于该模块的子权限。勾选后点确定，再在人员权限弹窗保存。</p>
        <div class="detail-perm-grid">
          <label v-for="item in detailPermOptions" :key="item.code" class="detail-perm-item">
            <input v-model="detailSelected" type="checkbox" :value="item.code" />
            <span><b>{{ item.name }}</b></span>
          </label>
        </div>
        <div v-if="!detailPermOptions.length" class="msg err">当前账号没有可下放的该模块子权限。</div>
        <div class="modal-foot">
          <button class="btn" type="button" @click="detailOpen = false">取消</button>
          <button class="btn primary" type="button" @click="savePermissionDetail">确定</button>
        </div>
      </div>
    </div>

    <div v-if="roleWindowOpen" class="role-window-mask" @click.self="closeRoleWindow">
      <div class="role-window" role="dialog" aria-modal="true" aria-labelledby="role-window-title">
        <div class="role-window-head">
          <h3 id="role-window-title">角色与权限模块</h3>
          <button class="btn sm" type="button" @click="closeRoleWindow">关闭</button>
        </div>
        <p class="hint">选择已有角色，或按模块权限组合创建新角色；生成后自动保存为默认值并选中。</p>
        <div class="field">
          <label>已有角色</label>
          <select v-model="selectedExistingRole" @change="chooseExistingRole">
            <option value="">请选择已有角色</option>
            <option v-for="r in roles" :key="r.code" :value="r.code">{{ r.name }}（{{ r.code }}）</option>
          </select>
        </div>
        <div v-if="canCreateRole" class="combo-section">
          <div class="combo-title">按模块权限组合生成新角色</div>
          <RoleCombinationForm compact @created="onComboRoleCreated" />
        </div>
      </div>
    </div>

    <div v-if="scopeOpen" class="modal-mask" @click.self="scopeOpen = false">
      <div class="modal person-drawer detail-drawer" role="dialog" aria-modal="true">
        <div class="detail-drawer-head">
          <span class="access-avatar">{{ (scopeData?.name || scopeData?.username || '用')[0] }}</span>
          <div>
            <b>{{ scopeData?.name || scopeData?.username || '—' }}</b>
            <small class="mono">{{ scopeData?.username || '—' }}</small>
          </div>
          <span class="access-role">{{ roleName(scopeData?.role) }}</span>
          <span class="detail-status" :class="scopeData?.status">{{ scopeData?.status === 'active' ? '启用' : '停用' }}</span>
          <button type="button" aria-label="关闭" @click="scopeOpen = false">✕</button>
        </div>
        <div v-if="scopeError" class="msg err">{{ scopeError }}</div>
        <div v-if="scopeData" class="info-grid detail-info">
          <div><label>登录账号</label><CopyField :value="scopeData.username" label="登录账号" /></div>
          <div><label>角色</label><b>{{ roleName(scopeData.role) }}</b></div>
          <div><label>上级 / 挂靠</label><b>{{ parentLabel(scopeData.parentUsername) }}</b></div>
          <div><label>状态</label><b>{{ scopeData.status === 'active' ? '启用' : '停用' }}</b></div>
          <div><label>关联站点</label><b>{{ relationText(scopeData.relatedStations) }}</b></div>
          <div><label>关联产品</label><b>{{ relationText(scopeData.relatedProducts) }}</b></div>
          <div><label>关联设备</label><b>{{ relationText(scopeData.relatedEquipment) }}</b></div>
          <div><label>备注</label><b>{{ scopeData.notes || '—' }}</b></div>
        </div>
        <div v-if="scopeData" class="effective-section">
          <label>当前生效权限</label>
          <p class="effective-note">角色默认 + 人员单独授权合并后的最终权限</p>
          <div v-for="group in groupedAllPerms" :key="group.name" class="effective-group">
            <b>{{ group.name }}</b>
            <div v-for="item in group.items" :key="item.code" class="effective-row">
              <span>{{ item.name }}</span>
              <span class="perm-tag" :class="permStatus(item.code, scopeRolePerms, scopeData.permissions || [])">
                {{ permStatus(item.code, scopeRolePerms, scopeData.permissions || []) }}
              </span>
            </div>
          </div>
        </div>
        <div class="modal-foot detail-foot">
          <button class="btn" type="button" @click="detailViewRole">查看角色</button>
          <template v-if="scopeData">
            <button class="btn" type="button" @click="detailChangeRole">改角色</button>
            <button class="btn primary" type="button" @click="detailEditPerms">编辑权限</button>
            <button class="btn" type="button" :disabled="scopeData.username === 'admin'" :title="scopeData.username === 'admin' ? '管理员不可停用' : ''" @click="toggleStatus">{{ scopeData.status === 'disabled' ? '启用' : '停用' }}</button>
            <button class="btn danger" type="button" :disabled="scopeData.username === 'admin'" :title="scopeData.username === 'admin' ? '管理员不可删除' : '存在业务引用时将被阻断'" @click="deletePerson">删除</button>
          </template>
          <span v-else class="mini">档案缺失：仅可查看账号信息，写操作不可用</span>
        </div>
      </div>
    </div>

    <div v-if="integrityOpen" class="modal-mask" @click.self="integrityOpen = false">
      <div class="modal person-drawer" role="dialog" aria-modal="true">
        <h3>人员关联一致性巡检</h3>
        <p class="sub">只读检查，不自动修改数据。</p>
        <div v-if="integrityIssues.length" class="integrity-list">
          <div v-for="(issue, i) in integrityIssues" :key="i" class="integrity-row">
            <span class="tag">{{ issue.type }}</span><b>{{ issue.target }}</b><small>{{ issue.suggestion }}</small>
          </div>
        </div>
        <div v-else class="empty">未发现悬空账号 / 档案 / 角色 / 边</div>
        <div class="modal-foot"><button class="btn primary" type="button" @click="integrityOpen = false">关闭</button></div>
      </div>
    </div>

    <div v-if="roleEditOpen" class="modal-mask" @click.self="roleEditOpen = false">
      <div class="modal" role="dialog" aria-modal="true">
        <h3>变更角色</h3>
        <div v-if="roleEditError" class="msg err">{{ roleEditError }}</div>
        <div class="field">
          <label>人员</label>
          <b>{{ roleEditPerson?.name || roleEditPerson?.username }}（{{ roleEditPerson?.username }}）</b>
        </div>
        <div class="field">
          <label>当前角色</label>
          <b>{{ roleName(roleEditPerson?.role) }}</b>
        </div>
        <div class="field">
          <label>新角色</label>
          <select v-model="roleEditCode">
            <option value="">请选择角色</option>
            <option v-for="r in assignableRoles" :key="r.code" :value="r.code">{{ r.name }}（{{ r.code }}）</option>
          </select>
        </div>
        <p class="hint">只能分配当前账号有权下放的角色；变更会写入审计日志。</p>
        <div class="modal-foot">
          <button class="btn" type="button" @click="roleEditOpen = false">取消</button>
          <button class="btn primary" type="button" :disabled="roleEditSaving" @click="saveRole">
            {{ roleEditSaving ? '保存中…' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <div v-if="qrPerson" class="modal-mask" @click.self="qrPerson = null">
      <div class="modal qr-modal" role="dialog" aria-modal="true">
        <div class="qr-head">
          <h3>账户登录二维码</h3>
          <button type="button" aria-label="关闭" @click="qrPerson = null">✕</button>
        </div>
        <p class="qr-sub">用手机扫描该二维码，即可快捷登录操作员端，无需输入账号密码。</p>
        <div class="qr-image"><img :src="qrDataUrl" alt="账户登录二维码" /></div>
        <p class="qr-url">手机需连同一 Wi-Fi：<a :href="qrUrl" target="_blank" rel="noopener">{{ qrUrl }}</a></p>
        <div class="qr-identity">
          <span class="qr-avatar">{{ (qrPerson.name || qrPerson.username || '用')[0] }}</span>
          <div>
            <b>{{ qrPerson.name || qrPerson.username }}</b>
            <small class="mono">{{ qrPerson.username }} <em>{{ roleName(qrPerson.role) }}</em></small>
          </div>
        </div>
        <div class="qr-meta">
          <div><label>凭证状态</label><b class="qr-valid">有效</b></div>
          <div><label>有效期</label><b>长期有效，可随时重置</b></div>
        </div>
        <div class="qr-actions">
          <button class="btn" type="button" @click="downloadQr">下载二维码</button>
          <button class="btn primary" type="button" @click="resetQr">重置二维码</button>
        </div>
        <p class="qr-warning">
          <b>安全提示</b><br />
          本二维码等同于登录凭证，请妥善保管；人员离职或凭证泄露请立即重置，旧码将自动失效。<br />
          二维码内含账户签名信息，服务端验证通过后才核验账号权限，码内不保存明文密码。
        </p>
      </div>
    </div>

    <div v-if="generatedCredentials" class="credential-toast">
      <b>已自动生成登录信息</b>
      <span>账号：{{ generatedCredentials.username }}</span>
      <span>初始密码：{{ generatedCredentials.password }}</span>
      <button type="button" @click="generatedCredentials = null">知道了</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import QRCode from 'qrcode'
import { useRouter } from 'vue-router'
import { api, getUser } from '../api'
import { sharedPerms } from '../stores/permStore'
import { usePersonnel } from '../composables/usePersonnel'
import PersonOrgTree from '../components/PersonOrgTree.vue'
import ModuleAccessTree from '../components/ModuleAccessTree.vue'
import FixedModuleNotice from '../components/FixedModuleNotice.vue'
import CopyField from '../components/CopyField.vue'
import RoleCombinationForm from '../components/RoleCombinationForm.vue'

const canView = computed(() => sharedPerms.value.some(p => p === 'person:manage' || p === 'system:user:manage' || p === 'system:role:manage'))
const canManage = computed(() => sharedPerms.value.some(p => p === 'system:user:manage' || p === 'system:role:manage'))
const canCreateRole = computed(() => sharedPerms.value.includes('system:role:manage'))
const DEFAULT_ROLE_KEY = 'mes_person_default_role'
const roleWindowOpen = ref(false)
const selectedExistingRole = ref('')
const roleNotice = ref('')
const { persons, loading, error, loadPersons } = usePersonnel()
const personNotice = ref('')
const roles = ref<any[]>([])
const keyword = ref('')
const parentKeyword = ref('')
const treeSelected = ref({ position: '', role: '' })
const modal = ref('')
const formError = ref('')
const generatedCredentials = ref<{ username: string; password: string } | null>(null)
const saving = ref(false)
const rolePermissions = ref<string[]>([])
const accessPerson = ref<any>(null)
const accessPermissions = ref<string[]>([])
const permissionError = ref('')
const permissionSaving = ref(false)
const detailOpen = ref(false)
const detailModule = ref<any>(null)
const detailSelected = ref<string[]>([])
const qrPerson = ref<any>(null)
const qrDataUrl = ref('')
const qrUrl = ref('')
const qrNonce = ref(0)
const router = useRouter()
const accessRolePerms = ref<string[]>([])
const scopeRolePerms = ref<string[]>([])
const form = ref<any>(emptyForm())
const permissionTree = ref<any[]>([])
const positionEditOpen = ref(false)
const positionFrom = ref('')
const positionTo = ref('')
const positionError = ref('')
const positionSaving = ref(false)
const relationOptions = reactive<any>({ stations: [], products: [], equipment: [] })
const linkOpen = ref(false)
const linkPerson = ref<any>(null)
const linkParent = ref('')
const linkError = ref('')
const linkSaving = ref(false)
const scopeOpen = ref(false)
const integrityOpen = ref(false)
const integrityIssues = ref<any[]>([])
const scopeData = ref<any>(null)
const scopeError = ref('')
const roleEditOpen = ref(false)
const roleEditPerson = ref<any>(null)
const roleEditCode = ref('')
const roleEditError = ref('')
const roleEditSaving = ref(false)

// 可下放的角色：目标角色的权限点必须是当前账号已持有的权限的子集。
const assignableRoles = computed(() => roles.value.filter(r => r.code !== 'admin'))

const modalTitle = computed(() => ({
  create: '新增人员与登录账户', edit: '编辑人员信息', access: '编辑人员权限',
}[modal.value] || ''))
const modulePermOptions = [
  { code: 'dashboard:view', key: 'dashboard', name: '主管看板', path: '/dashboard' },
  { code: 'person:manage', key: 'person', name: '人员管理', path: '/person' },
  { code: 'material:manage', key: 'material', name: '物料管理', path: '/material' },
  { code: 'method:manage', key: 'method', name: '工艺管理', path: '/method' },
  { code: 'environment:manage', key: 'environment', name: '共享资料库', path: '/environment' },
  { code: 'quality:manage', key: 'ncr', name: '不良处置', path: '/ncr' },
]
const assignableModulePerms = computed(() => modulePermOptions.filter(item => sharedPerms.value.includes(item.code)))
const detailPermOptions = computed(() => {
  const rows: any[] = []
  const seen = new Set<string>()
  permissionTree.value.forEach((group: any) => {
    (group.children || []).forEach((node: any) => {
      const code = String(node.permission || '')
      if (!code || node.moduleKey !== detailModule.value?.key || seen.has(code)) return
      if (!sharedPerms.value.includes(code)) return
      seen.add(code)
      rows.push({ code, name: node.name || code, path: node.route || '' })
    })
  })
  return rows
})
const personAssignableCodes = computed(() => {
  const codes = new Set(modulePermOptions.map(item => item.code).filter(code => sharedPerms.value.includes(code)))
  permissionTree.value.forEach((group: any) => {
    (group.children || []).forEach((node: any) => {
      const code = String(node.permission || '')
      if (code && sharedPerms.value.includes(code)) codes.add(code)
    })
  })
  return Array.from(codes)
})
const groupedAllPerms = computed(() => permissionTree.value
  .map((group: any) => ({
    name: String(group.name || '未分组'),
    items: (group.children || [])
      .filter((node: any) => !!node.permission)
      .map((node: any) => ({
        code: String(node.permission),
        name: String(node.name || node.permission),
        path: String(node.route || ''),
        moduleKey: String(node.moduleKey || ''),
      })),
  }))
  .filter((group: any) => group.items.length))
const moduleParentByKey: Record<string, string> = {
  dashboard: 'dashboard:view', material: 'material:manage', method: 'method:manage',
  person: 'person:manage', environment: 'environment:manage', machine: 'machine:manage',
}
const allParentCodes = Object.values(moduleParentByKey)
function canAssignPerm(code: string) { return personAssignableCodes.value.includes(code) }
function permStatus(code: string, rolePerms: string[], effectivePerms: string[]) {
  if (rolePerms.includes(code)) return '继承'
  if (effectivePerms.includes(code)) return '单独授权'
  return '未授权'
}
function permLabel(code: string) {
  for (const group of groupedAllPerms.value) {
    const hit = group.items.find((item: any) => item.code === code)
    if (hit) return hit.name
  }
  return code
}
function parentCodeOf(item: any) {
  const parent = moduleParentByKey[String(item.moduleKey || '')]
  return parent && item.code !== parent ? parent : ''
}
function inheritedLock(code: string) { return accessRolePerms.value.includes(code) }
function childLocked(item: any) {
  const parent = parentCodeOf(item)
  return !!parent && !accessPermissions.value.includes(parent)
}
function togglePermission(item: any, event: Event) {
  if (inheritedLock(item.code) || childLocked(item) || !canAssignPerm(item.code)) return
  const checked = (event.target as HTMLInputElement).checked
  const next = new Set(accessPermissions.value.filter(code => !inheritedLock(code)))
  if (checked) {
    const parent = parentCodeOf(item)
    if (parent && canAssignPerm(parent)) next.add(parent)
    next.add(item.code)
  } else {
    next.delete(item.code)
    if (allParentCodes.includes(item.code)) {
      groupedAllPerms.value.forEach(group => group.items.forEach((child: any) => {
        if (parentCodeOf(child) === item.code) next.delete(child.code)
      }))
    }
  }
  accessPermissions.value = Array.from(next)
}
function friendlyPermissionError(error: any): string {
  const text = String(error?.message || error || '权限保存失败')
  if (text.includes('未知权限')) return '存在系统未登记的权限项，请刷新后重试。'
  const parentMatch = text.match(/请先勾选模块权限：(.+)/)
  if (parentMatch) {
    const names = parentMatch[1].split(/[,，]/).map(s => permLabel(s.trim())).join('、')
    return `请先勾选「${names}」模块，再分配其下子权限。`
  }
  const deniedMatch = text.match(/当前账号不能分配未持有的权限：(.+)/)
  if (deniedMatch) {
    const names = deniedMatch[1].split(/[,，]/).map(s => permLabel(s.trim())).join('、')
    return `当前账号不能分配未持有的权限：${names}。`
  }
  if (text.includes('系统管理员权限不可变更')) return '系统管理员权限不可变更。'
  if (text.includes('人员记录不存在') || text.includes('账号不存在')) return '人员记录不存在，请刷新列表后重试。'
  return text
}
const selectedRoleLabel = computed(() => {
  const role = roles.value.find(r => r.code === form.value.role)
  return role ? `${role.name}（${role.code}）` : '请选择角色'
})

const filteredPersons = computed(() => persons.value.filter(p => {
  if (treeSelected.value.position && (p.position || '未分配岗位') !== treeSelected.value.position) return false
  if (treeSelected.value.role && (p.role || '未分配角色') !== treeSelected.value.role) return false
  const q = keyword.value.trim().toLowerCase()
  if (q && !`${p.name} ${p.username} ${p.position}`.toLowerCase().includes(q)) return false
  const pq = parentKeyword.value.trim().toLowerCase()
  if (pq && !parentLabel(p.parentUsername).toLowerCase().includes(pq)) return false
  return true
}))

function emptyForm() {
  return { username: '', password: '', name: '', role: '', position: '', parentUsername: getUser()?.username || '', status: 'active', relatedStations: [], relatedProducts: [], relatedEquipment: [], notes: '' }
}
const allParentOptions = computed(() => {
  const me = getUser()
  const rows = [...persons.value.map((p: any) => ({ username: p.username, name: p.name || p.username }))]
  if (me?.username && !rows.some(p => p.username === me.username)) rows.unshift({ username: me.username, name: me.name || me.username })
  return rows
})
const parentOptions = computed(() => allParentOptions.value.filter(p => p.username !== form.value.username))
const linkOptions = computed(() => allParentOptions.value.filter(p => p.username !== linkPerson.value?.username))
function parentLabel(username?: string) {
  if (!username) return '—'
  const hit = allParentOptions.value.find(p => p.username === username)
  return hit ? `${hit.name}（${hit.username}）` : username
}
function roleName(code?: string) { return roles.value.find(r => r.code === code)?.name || code || '—' }
function clearAccountFields() {
  form.value.username = ''
  form.value.password = ''
  formError.value = ''
}
function selectTree(value: { position: string; role: string }) { treeSelected.value = value }
function openPositionEdit(position: string) {
  positionFrom.value = position
  positionTo.value = position
  positionError.value = ''
  positionEditOpen.value = true
}
async function savePosition() {
  positionError.value = ''
  const next = positionTo.value.trim()
  if (!next) { positionError.value = '请输入新岗位名称'; return }
  if (next === positionFrom.value) { positionEditOpen.value = false; return }
  positionSaving.value = true
  try {
    await api.renamePersonPosition(positionFrom.value, next)
    if (treeSelected.value.position === positionFrom.value) treeSelected.value = { ...treeSelected.value, position: next }
    positionEditOpen.value = false
    await reload()
  } catch (e: any) {
    positionError.value = e.message || '岗位保存失败'
  } finally {
    positionSaving.value = false
  }
}
async function reload() { await loadPersons() }
async function onComboRoleCreated(role: any) {
  try { roles.value = await api.roles() } catch { roles.value = [] }
  applyRole(role.code, role.permissions || [])
  closeRoleWindow()
}

function readDefaultRole() {
  try { return localStorage.getItem(DEFAULT_ROLE_KEY) || '' } catch { return '' }
}
function saveDefaultRole(code: string) {
  try { localStorage.setItem(DEFAULT_ROLE_KEY, code) } catch { /* 本地存储不可用时忽略 */ }
}
function applyRole(code: string, permissions?: string[]) {
  form.value.role = code
  selectedExistingRole.value = code
  rolePermissions.value = permissions || roles.value.find(r => r.code === code)?.permissions || []
  saveDefaultRole(code)
  roleNotice.value = '已保存为默认角色并选中'
}
function openRoleWindow() {
  if (modal.value === 'edit') return
  selectedExistingRole.value = form.value.role || readDefaultRole()
  roleNotice.value = ''
  roleWindowOpen.value = true
}
function closeRoleWindow() {
  roleWindowOpen.value = false
}
function chooseExistingRole() {
  if (!selectedExistingRole.value) return
  applyRole(selectedExistingRole.value)
  closeRoleWindow()
}
function openCreate() {
  const defaultRole = readDefaultRole()
  form.value = { ...emptyForm(), role: roles.value.some(r => r.code === defaultRole) ? defaultRole : '' }
  formError.value = ''; roleNotice.value = ''; rolePermissions.value = []; modal.value = 'create'
}
function openEdit(p: any) {
  const person = { ...(p || {}) }
  delete person.phone
  delete person.department
  form.value = {
    ...emptyForm(), ...person, password: '',
    relatedStations: (person.relatedStations || []).map((item: any) => typeof item === 'string' ? item : item.code).filter(Boolean),
    relatedProducts: (person.relatedProducts || []).map((item: any) => typeof item === 'string' ? item : item.code).filter(Boolean),
    relatedEquipment: (person.relatedEquipment || []).map((item: any) => typeof item === 'string' ? item : item.code).filter(Boolean),
  }
  formError.value = ''; rolePermissions.value = p.permissions || []; modal.value = 'edit'
}
function linkPayload(p: any, parent: string) {
  return {
    username: p.username,
    name: p.name || p.username,
    role: p.role || '',
    department: p.department || '',
    position: p.position || '',
    parentUsername: parent,
    phone: p.phone || '',
    status: p.status || 'active',
    moduleGrants: p.moduleGrants || {},
    relatedStations: (p.relatedStations || []).map((item: any) => typeof item === 'string' ? item : item.code).filter(Boolean),
    relatedProducts: (p.relatedProducts || []).map((item: any) => typeof item === 'string' ? item : item.code).filter(Boolean),
    relatedEquipment: (p.relatedEquipment || []).map((item: any) => typeof item === 'string' ? item : item.code).filter(Boolean),
    notes: p.notes || '',
  }
}
function openLink(p: any) {
  linkPerson.value = p
  linkParent.value = p.parentUsername || ''
  linkError.value = ''
  linkOpen.value = true
}
async function saveLink() {
  if (!linkPerson.value) return
  linkError.value = ''
  linkSaving.value = true
  try {
    await api.updatePerson(linkPerson.value.username, linkPayload(linkPerson.value, linkParent.value))
    linkOpen.value = false
    await reload()
  } catch (e: any) {
    linkError.value = e.message || '挂靠保存失败'
  } finally {
    linkSaving.value = false
  }
}
async function unlink(p: any) {
  if (!p.parentUsername) return
  error.value = ''
  try {
    await api.updatePerson(p.username, linkPayload(p, ''))
    await reload()
  } catch (e: any) {
    error.value = e.message || '取消挂靠失败'
  }
}

async function openAccess(p: any) {
  accessPerson.value = p
  permissionError.value = ''
  const allowed = new Set(personAssignableCodes.value)
  accessPermissions.value = (p.permissions || []).filter((code: string) => allowed.has(code))
  modal.value = 'access'
  try { accessRolePerms.value = await api.rolePerms(p.role || '') } catch { accessRolePerms.value = [] }
  try {
    const r: any = await api.personPermissions(p.username)
    accessPermissions.value = (r.permissions || []).filter((code: string) => allowed.has(code))
  } catch { /* 保留列表中的权限缓存 */ }
}
function relationText(items: any[]) {
  if (!Array.isArray(items) || !items.length) return '—'
  return items.map(item => item?.name || item?.code || '').filter(Boolean).join('、')
}
const relationGroups = computed(() => [
  { key: 'relatedStations', label: '关联站点', items: relationOptions.stations || [] },
  { key: 'relatedProducts', label: '关联产品', items: relationOptions.products || [] },
  { key: 'relatedEquipment', label: '关联设备', items: relationOptions.equipment || [] },
])
function relationSelected(key: string, code: string) {
  return (form.value[key] || []).includes(code)
}
function toggleRelation(key: string, code: string, checked: boolean) {
  const next = new Set(form.value[key] || [])
  if (checked) next.add(code)
  else next.delete(code)
  form.value[key] = Array.from(next)
}
function toggleAllRelations(group: any, checked: boolean) {
  form.value[group.key] = checked ? group.items.map((item: any) => item.code) : []
}
async function renderQr() {
  if (!qrPerson.value) return
  let origin = window.location.origin
  try {
    const info = await api.lanInfo()
    if (info.secureBase) origin = info.secureBase
    else if (info.recommended) origin = info.recommended
    else if (info.ips?.length) origin = `http://${info.ips[0]}:8007`
  } catch { /* 局域网信息不可用时退回当前域名 */ }
  const params = new URLSearchParams({
    account: String(qrPerson.value.username || ''),
    name: String(qrPerson.value.name || qrPerson.value.username || ''),
    role: String(qrPerson.value.role || ''),
    v: String(qrNonce.value),
  })
  qrUrl.value = `${origin}/m/login?${params.toString()}`
  qrDataUrl.value = await QRCode.toDataURL(qrUrl.value, {
    width: 260, margin: 1, color: { dark: '#1E2126', light: '#FFFFFF' },
  })
}
async function openQr(p: any) {
  qrPerson.value = p
  qrNonce.value = Date.now()
  await renderQr()
}
async function resetQr() {
  qrNonce.value = Date.now()
  await renderQr()
  error.value = '二维码已重置，旧码即刻失效'
}
function downloadQr() {
  if (!qrDataUrl.value || !qrPerson.value) return
  const a = document.createElement('a')
  a.href = qrDataUrl.value
  a.download = `${qrPerson.value.username}-登录二维码.png`
  a.click()
}
async function openScope(p: any) {
  scopeError.value = ''
  scopeData.value = null
  scopeOpen.value = true
  try { scopeRolePerms.value = await api.rolePerms(p.role || '') } catch { scopeRolePerms.value = [] }
  try {
    scopeData.value = await api.personScope(p.username)
  } catch (e: any) {
    scopeError.value = e.message || '人员详情加载失败'
  }
}
async function openIntegrity() {
  integrityOpen.value = true
  try {
    const r: any = await api.personIntegrity()
    integrityIssues.value = r.issues || []
  } catch { integrityIssues.value = [] }
}
async function rowToggleStatus(p: any) {
  if (!p || p.username === 'admin' || p.role === 'admin') return
  const next = p.status === 'disabled' ? 'active' : 'disabled'
  if (!window.confirm(`确认${next === 'disabled' ? '停用' : '启用'} ${p.username}？`)) return
  try {
    await api.personStatus(p.username, next)
    p.status = next
    personNotice.value = `已${next === 'disabled' ? '停用' : '启用'} ${p.username}`
  } catch (e: any) { error.value = e.message }
}
async function rowDelete(p: any) {
  if (!p || p.username === 'admin' || p.role === 'admin') return
  if (!window.confirm(`确认删除账号 ${p.username}？存在业务引用时会被阻断。`)) return
  try {
    await api.personDelete(p.username)
    await loadPersons()
    personNotice.value = `已删除 ${p.username}`
  } catch (e: any) { error.value = e.message || '删除失败' }
}
async function toggleStatus() {
  const cur = scopeData.value
  if (!cur || cur.username === 'admin') return
  const next = cur.status === 'disabled' ? 'active' : 'disabled'
  if (!window.confirm(`确认${next === 'disabled' ? '停用' : '启用'} ${cur.username}？`)) return
  try {
    await api.personStatus(cur.username, next)
    cur.status = next
    await loadPersons()
    personNotice.value = `已${next === 'disabled' ? '停用' : '启用'} ${cur.username}`
  } catch (e: any) { error.value = e.message }
}
async function deletePerson() {
  const cur = scopeData.value
  if (!cur || cur.username === 'admin') return
  if (!window.confirm(`确认删除账号 ${cur.username}？存在业务引用时会被阻断。`)) return
  try {
    await api.personDelete(cur.username)
    scopeOpen.value = false
    await loadPersons()
    personNotice.value = `已删除 ${cur.username}`
  } catch (e: any) { error.value = e.message || '删除失败' }
}
function detailViewRole() {
  scopeOpen.value = false
  router.push('/roles')
}
function detailChangeRole() {
  const p = scopeData.value
  scopeOpen.value = false
  if (p) openRole(p)
}
function detailEditPerms() {
  const p = scopeData.value
  scopeOpen.value = false
  if (p) void openAccess(p)
}
function openRole(p: any) {
  roleEditError.value = ''
  roleEditPerson.value = p
  roleEditCode.value = p.role || ''
  roleEditOpen.value = true
}
async function saveRole() {
  if (!roleEditPerson.value) return
  const code = roleEditCode.value
  if (!code) { roleEditError.value = '请选择角色'; return }
  if (code === roleEditPerson.value.role) { roleEditOpen.value = false; return }
  roleEditError.value = ''
  roleEditSaving.value = true
  try {
    await api.setPersonRole(roleEditPerson.value.username, code)
    roleEditOpen.value = false
    await reload()
  } catch (e: any) {
    roleEditError.value = e.message || '角色变更失败'
  } finally {
    roleEditSaving.value = false
  }
}
function openPermissionDetail(item: any) {
  detailModule.value = item
  detailSelected.value = detailPermOptions.value
    .map(option => option.code)
    .filter(code => accessPermissions.value.includes(code))
  detailOpen.value = true
}
function savePermissionDetail() {
  if (!detailModule.value) return
  const current = new Set(accessPermissions.value)
  detailPermOptions.value.forEach(option => current.delete(option.code))
  detailSelected.value.forEach(code => current.add(code))
  if (detailSelected.value.length) current.add(detailModule.value.code)
  accessPermissions.value = Array.from(current)
  detailOpen.value = false
}
async function resetAccessPermissions() {
  if (!accessPerson.value) return
  permissionError.value = ''
  permissionSaving.value = true
  try {
    await api.resetPersonPermissions(accessPerson.value.username)
    modal.value = ''
    await reload()
  } catch (e: any) { permissionError.value = friendlyPermissionError(e) }
  finally { permissionSaving.value = false }
}
async function saveAccessPermissions() {
  if (!accessPerson.value) return
  permissionError.value = ''
  permissionSaving.value = true
  try {
    await api.setPersonPermissions(accessPerson.value.username, accessPermissions.value)
    modal.value = ''
    await reload()
  } catch (e: any) {
    permissionError.value = friendlyPermissionError(e)
  } finally {
    permissionSaving.value = false
  }
}

async function save() {
  formError.value = ''
  if (!form.value.name.trim()) { formError.value = '请输入姓名'; return }
  if (modal.value === 'create') {
    if (!form.value.role) { formError.value = '请选择角色'; return }
  } else if (form.value.password && form.value.password.length < 6) {
    formError.value = '重置密码至少 6 位，留空则不修改'
    return
  }
  saving.value = true
  try {
    const payload = { ...form.value }
    delete payload.phone
    delete payload.department
    if (modal.value === 'create') {
      const result: any = await api.createPerson(payload)
      generatedCredentials.value = result?.generatedCredentials || null
    } else await api.updatePerson(payload.username, payload)
    modal.value = ''; await reload()
  } catch (e: any) { formError.value = e.message || '保存失败' }
  finally { saving.value = false }
}

watch(() => form.value.role, async (code) => {
  if (!code) { rolePermissions.value = []; return }
  try { rolePermissions.value = await api.rolePerms(code) } catch { rolePermissions.value = [] }
})

onMounted(async () => {
  if (!canView.value) return
  try {
    const tree: any = await api.functionTree()
    permissionTree.value = tree?.nodes || []
  } catch { permissionTree.value = [] }
  await reload()
  try { roles.value = await api.roles() } catch { roles.value = [] }
  try {
    const data: any = await api.relationOptions()
    relationOptions.stations = data.stations || []
    relationOptions.products = data.products || []
    relationOptions.equipment = data.equipment || []
  } catch { /* 选项加载失败不阻塞人员列表 */ }
})
</script>

<style scoped>
.person-page { max-width: 1180px; margin: 0 auto; }
.head { display: flex; justify-content: space-between; gap: 16px; margin-bottom: 16px; }
.head h2 { font-size: 22px; }
.sub { color: var(--muted); font-size: 13px; margin-top: 6px; }
.row, .toolbar { display: flex; gap: 8px; flex-wrap: wrap; }
.person-layout { display: grid; grid-template-columns: 240px minmax(0, 1fr); gap: 12px; }
.tree-panel, .list-panel { background: var(--white); border: 1px solid var(--line); border-radius: 8px; padding: 12px; min-width: 0; }
.panel-title { font-weight: 700; margin-bottom: 8px; }
.toolbar { margin-bottom: 12px; }
.toolbar input { flex: 1; min-width: 180px; }
table { width: 100%; border-collapse: collapse; }
th, td { text-align: left; padding: 9px 8px; border-bottom: 1px solid var(--line); font-size: 13px; }
th { color: var(--muted); font-weight: 600; }
.empty { text-align: center; color: var(--muted); padding: 26px; }
.link { border: 0; background: transparent; color: var(--tech-blue); cursor: pointer; padding: 0; }
.combo-section { border: 1px solid var(--tech-blue-line); background: var(--tech-blue-soft); border-radius: 8px; padding: 12px; margin: 0 0 12px; }
.combo-title { font-weight: 700; font-size: 13px; margin-bottom: 8px; }
.role-select { width: 100%; height: 38px; display: flex; align-items: center; justify-content: space-between; border: 1px solid var(--line); border-radius: 7px; padding: 0 10px; background: var(--white); color: var(--ink); cursor: pointer; text-align: left; }
.role-select:disabled { opacity: .55; cursor: not-allowed; }
.role-notice { display: inline-block; margin-top: 4px; color: var(--tech-blue); font-size: 11px; }
.role-window-mask { position: fixed; inset: 0; z-index: 120; display: grid; place-items: center; padding: 16px; background: rgba(4,8,18,.72); }
.role-window { width: min(720px, 100%); max-height: 88vh; overflow: auto; background: var(--white); border-radius: 10px; padding: 18px; }
.role-window-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 10px; }
.role-window-head h3 { font-size: 18px; }
.hint { color: var(--muted); font-size: 12px; margin: 0 0 12px; }
.grid2 { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 10px; }
.account-clear-row { display: flex; align-items: center; gap: 10px; margin: -2px 0 12px; font-size: 11px; color: var(--muted); }
.account-clear-row .link { border: 0; background: transparent; color: var(--tech-blue); cursor: pointer; padding: 0; font-size: 12px; }
.field { margin-bottom: 10px; }
.field label { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
.modal-mask { position: fixed; inset: 0; background: rgba(4,8,18,.6); display: grid; place-items: center; z-index: 80; padding: 16px; }
.modal { width: 100%; max-width: 680px; max-height: min(90dvh, 880px); overflow: auto; background: var(--white); border-radius: 10px; padding: 20px; }
.position-modal, .link-modal { max-width: 420px; }
.modal h3 { margin-bottom: 14px; }
.modal-foot { display: flex; justify-content: flex-end; gap: 10px; margin-top: 14px; }
.module-perm-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-top: 10px; }
.module-perm-item { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; border: 1px solid var(--line); border-radius: 7px; padding: 9px 10px; }
.module-perm-item:hover { border-color: var(--tech-blue-line); background: var(--tech-blue-soft); }
.module-perm-main { display: flex; align-items: flex-start; gap: 8px; min-width: 0; cursor: pointer; }
.module-perm-item input { width: auto; margin-top: 2px; }
.module-perm-item span { display: grid; gap: 2px; min-width: 0; }
.module-perm-item b { font-size: 12px; }
.module-perm-item small { color: var(--muted); font-size: 10px; }
.detail-mask { z-index: 130; }
.detail-modal { width: min(680px, 100%); max-height: 86vh; overflow: auto; }
.info-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 16px; }
.info-grid > div { display: grid; gap: 3px; min-width: 0; }
.info-grid label { color: var(--muted); font-size: 11px; }
.info-grid b { font-size: 13px; word-break: break-all; }
.perm-section { margin-top: 12px; }
.perm-section > label { display: block; color: var(--muted); font-size: 11px; margin-bottom: 6px; }
.perm-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.perm-chips .chip { border: 1px solid var(--line); border-radius: 999px; padding: 3px 9px; font-size: 11px; background: var(--tech-blue-soft); }
@media (max-width: 680px) { .info-grid { grid-template-columns: 1fr; } }
.detail-perm-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-top: 10px; }
.detail-perm-item { display: flex; align-items: center; gap: 8px; border: 1px solid var(--line); border-radius: 7px; padding: 9px 10px; cursor: pointer; }
.detail-perm-item input { width: auto; }
.detail-perm-item span { display: grid; gap: 2px; min-width: 0; }
.detail-perm-item small { color: var(--muted); font-size: 10px; }

/* 设计稿：单表人员列表 + 右侧编辑抽屉 */
.person-layout { grid-template-columns: minmax(0, 1fr); }
.tree-panel { display: none; }
.head .btn.primary { background: var(--red); border-color: var(--red); color: #fff; }
.head .btn.primary:hover { background: #C41625; }
.list-panel th { background: #F7F8FA; color: #6B7076; border-bottom: 1px solid #E8EAED; }
.modal-mask:has(.person-drawer) { justify-content: flex-end; align-items: stretch; padding: 0; }
.modal.person-drawer {
  max-width: 420px; width: 420px; height: 100vh; max-height: 100vh;
  border-radius: 0; box-shadow: -8px 0 30px rgba(20,24,31,.12);
}
.person-drawer .modal-foot { position: sticky; bottom: 0; background: #fff; padding: 12px 0 0; }
.person-drawer .btn.primary { background: var(--red); border-color: var(--red); }

/* 账户登录二维码弹窗 */
.qr-modal { max-width: 480px; padding: 24px; }
.qr-head { display: flex; align-items: center; justify-content: space-between; }
.qr-head h3 { font-size: 18px; margin: 0; }
.qr-head button { border: 0; background: transparent; color: var(--muted); font-size: 16px; cursor: pointer; }
.qr-sub { font-size: 12px; color: var(--muted); margin: 8px 0 18px; line-height: 1.6; }
.qr-image { width: 180px; height: 180px; margin: 0 auto; border: 1px solid #E8EAED; border-radius: 10px; padding: 8px; box-shadow: 0 4px 14px rgba(20,24,31,.06); }
.qr-image img { width: 100%; height: 100%; display: block; }
.qr-url { text-align: center; font-size: 11px; color: #9A9EA3; margin: 10px 0 0; word-break: break-all; }
.qr-url a { color: var(--red); text-decoration: none; }
.qr-identity { display: flex; align-items: center; justify-content: center; gap: 10px; margin-top: 16px; }
.qr-avatar { width: 34px; height: 34px; border-radius: 50%; background: #E8EAED; color: #4A4E52; display: grid; place-items: center; font-weight: 700; }
.qr-identity b { display: block; font-size: 15px; color: #242629; }
.qr-identity small { display: block; font-size: 11px; color: #8B8F94; margin-top: 2px; }
.qr-identity em { font-style: normal; margin-left: 6px; padding: 1px 6px; border-radius: 8px; background: #F0F2F5; color: #6B7076; }
.qr-meta { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 20px; padding: 12px 0; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.qr-meta label { display: block; font-size: 11px; color: #9A9EA3; margin-bottom: 4px; }
.qr-meta b { font-size: 13px; color: #242629; }
.qr-valid { display: inline-block; padding: 2px 8px; border-radius: 10px; background: #E8F4EE; color: #1A7A4C; }
.qr-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 16px; }
.qr-actions .btn.primary { background: var(--red); border-color: var(--red); }
.qr-warning { margin-top: 16px; padding: 12px; border-radius: 8px; background: #FDECEA; color: #B22A36; font-size: 11px; line-height: 1.7; }

/* 权限抽屉：分组勾选 */
.access-head, .detail-drawer-head { display: flex; align-items: center; gap: 10px; padding-bottom: 14px; border-bottom: 1px solid #ECEEF0; }
.access-avatar { width: 38px; height: 38px; border-radius: 8px; background: #E8EAED; color: #4A4E52; display: grid; place-items: center; font-weight: 700; flex: none; }
.access-head > div, .detail-drawer-head > div { min-width: 0; flex: 1; }
.access-head b, .detail-drawer-head b { display: block; font-size: 15px; color: #242629; }
.access-head small, .detail-drawer-head small { display: block; font-size: 11px; color: #8B8F94; margin-top: 2px; }
.access-role, .detail-status { padding: 3px 8px; border-radius: 10px; background: #FDECEA; color: #D81E2E; font-size: 11px; font-weight: 600; white-space: nowrap; }
.detail-status { background: #E8F4EE; color: #1A7A4C; }
.detail-status.disabled { background: #F0F2F5; color: #8B8F94; }
.access-note { margin: 12px 0 16px; padding: 10px 12px; border-radius: 7px; background: #F7F8FA; color: #6B7076; font-size: 11px; line-height: 1.7; }
.perm-group-block { border-bottom: 1px solid #ECEEF0; padding: 12px 0; }
.perm-group-block > b { display: block; font-size: 12px; color: #242629; margin-bottom: 8px; }
.perm-grid { display: grid; gap: 4px; }
.perm-grid-item { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 5px 6px; border-radius: 6px; }
.perm-grid-item:hover { background: #F7F8FA; }
.perm-grid-item.muted { opacity: .55; }
.perm-grid-item.inherited { background: #F0F2F5; border-radius: 6px; }
.perm-grid-item.inherited input:checked { accent-color: #8B8F94; }
.perm-grid-item.single { background: #FFF7F6; border-radius: 6px; }
.perm-grid-item.single input { accent-color: #D81E2E; }
.perm-grid-item input:disabled { cursor: not-allowed; }
.perm-grid-item label { display: flex; align-items: center; gap: 7px; font-size: 12px; color: #4A4E52; cursor: pointer; min-width: 0; }
.perm-grid-item input { width: 14px; height: 14px; accent-color: #D81E2E; }
.perm-grid-item small { color: #9A9EA3; font-size: 10px; overflow: hidden; text-overflow: ellipsis; }
.perm-tag { flex: none; font-size: 10px; padding: 2px 6px; border-radius: 8px; background: #F0F2F5; color: #8B8F94; }
.perm-tag.继承 { background: #E8F4EE; color: #1A7A4C; }
.perm-tag.单独授权 { background: #FDECEA; color: #D81E2E; }

/* 人员详情抽屉 */
.detail-drawer { width: 460px; max-width: 94vw; }
.detail-drawer-head button { border: 0; background: transparent; color: #8B8F94; font-size: 15px; cursor: pointer; }
.detail-info { margin-top: 14px; padding-bottom: 14px; border-bottom: 1px solid #ECEEF0; }
.effective-section { margin-top: 14px; }
.effective-section > label { display: block; font-size: 14px; font-weight: 700; color: #242629; }
.effective-note { font-size: 11px; color: #9A9EA3; margin: 4px 0 12px; }
.effective-group { margin-bottom: 12px; }
.effective-group > b { display: block; font-size: 12px; color: #6B7076; margin-bottom: 4px; }
.effective-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 5px 0; border-bottom: 1px solid #F3F4F6; font-size: 12px; color: #4A4E52; }
.effective-row small { color: #9A9EA3; font-size: 10px; margin-left: 4px; }
.credential-toast { position: fixed; right: 24px; bottom: 24px; z-index: 200; background: #fff; border: 1px solid #E8EAED; border-left: 4px solid var(--red); border-radius: 10px; box-shadow: 0 12px 32px rgba(20,24,31,.16); padding: 14px 16px; display: grid; gap: 6px; font-size: 13px; }
.credential-toast b { color: #242629; }
.credential-toast span { color: #4A4E52; }
.credential-toast button { margin-top: 4px; border: 0; border-radius: 6px; background: var(--red); color: #fff; padding: 6px 12px; cursor: pointer; }
.detail-foot { position: sticky; bottom: 0; background: #fff; padding: 12px 0 0; }
.detail-foot .btn.primary { background: var(--red); border-color: var(--red); }
.btn.sm { padding: 5px 10px; font-size: 12px; }
.relation-block { border: 1px solid var(--line); border-radius: 7px; padding: 8px 10px; margin-top: 10px; }
.relation-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.relation-card { border: 1px solid var(--line); border-radius: 8px; padding: 8px; min-width: 0; }
.relation-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
.relation-head b { font-size: 12px; color: #242629; }
.relation-head span { font-size: 10px; color: var(--muted); white-space: nowrap; }
.relation-actions { display: flex; gap: 8px; margin: 6px 0; }
.relation-actions button { border: 0; background: transparent; color: var(--red); font-size: 10px; cursor: pointer; padding: 0; }
.relation-items { display: grid; gap: 4px; max-height: 132px; overflow: auto; }
.relation-items label { display: flex; align-items: flex-start; gap: 6px; padding: 5px 6px; border-radius: 6px; font-size: 11px; color: #4A4E52; line-height: 1.45; cursor: pointer; }
.relation-items label:hover { background: #F7F8FA; }
.relation-items label.active { background: #FDECEA; color: #B22A36; }
.relation-items input { width: 13px; height: 13px; margin-top: 1px; accent-color: var(--red); flex: none; }
.relation-items span { word-break: break-all; }
@media (max-width: 900px) { .person-layout { grid-template-columns: 1fr; } .relation-grid { grid-template-columns: 1fr; } }
@media (max-width: 768px) { .head { flex-direction: column; } .grid2 { grid-template-columns: 1fr; } .module-perm-grid, .detail-perm-grid { grid-template-columns: 1fr; } }
</style>
