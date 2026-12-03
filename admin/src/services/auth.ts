/** 角色常量与权限判断（纯逻辑，无 JSX） */

export const ROLE = {
  ADMIN: "ADMIN",
  OPERATOR: "OPERATOR",
  EDITOR: "EDITOR",
} as const;

export type Role = (typeof ROLE)[keyof typeof ROLE];

export const ROLE_LABEL: Record<string, string> = {
  ADMIN: "管理员",
  OPERATOR: "运营",
  EDITOR: "后台用户",
};

export const ROLE_DESC: Record<string, string> = {
  ADMIN: "全部权限：用户管理、课程增删、审核、解析",
  OPERATOR: "审核上传内容、触发解析、下架",
  EDITOR: "上传视频、编辑课程信息、维护小节",
};

/**
 * 角色能否执行某操作。
 *
 * 注意：这只是**前端按钮显隐**，真正的拦截在后端 SecurityConfig。
 * 前端不能作为安全边界。
 */
export function can(role: string | null | undefined, action: string): boolean {
  if (!role) return false;
  const r = role.toUpperCase();

  switch (action) {
    case "manage_users":
    case "manage_groups":
    case "delete_course":
      return r === ROLE.ADMIN;

    case "review":
    case "parse":
      return r === ROLE.ADMIN || r === ROLE.OPERATOR;

    case "edit_course":
    case "upload":
    case "view_admin":
      return r === ROLE.ADMIN || r === ROLE.OPERATOR || r === ROLE.EDITOR;

    default:
      return false;
  }
}

const ROLE_KEY = "zhiyan_admin_role";

export function currentRole(): string | null {
  return localStorage.getItem(ROLE_KEY);
}

export function setCurrentRole(role: string | null): void {
  if (role) {
    localStorage.setItem(ROLE_KEY, role.toUpperCase());
  } else {
    localStorage.removeItem(ROLE_KEY);
  }
}

export function clearRole(): void {
  localStorage.removeItem(ROLE_KEY);
}
