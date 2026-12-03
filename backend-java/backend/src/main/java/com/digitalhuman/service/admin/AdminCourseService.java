package com.digitalhuman.service.admin;

import com.digitalhuman.dto.admin.AdminCourseDto;
import com.digitalhuman.dto.admin.AdminCourseRequest;
import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.model.CourseEntity;
import com.digitalhuman.model.CourseSectionEntity;
import com.digitalhuman.model.ParseJobEntity;
import com.digitalhuman.repository.CourseGroupRepository;
import com.digitalhuman.repository.CourseRepository;
import com.digitalhuman.repository.CourseSectionRepository;
import com.digitalhuman.service.ParseJobService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** 后台课程管理。 */
@Slf4j
@Service
public class AdminCourseService {

    private final CourseRepository courseRepo;
    private final CourseSectionRepository sectionRepo;
    private final CourseGroupRepository groupRepo;
    private final ParseJobService jobService;

    public AdminCourseService(CourseRepository courseRepo,
                              CourseSectionRepository sectionRepo,
                              CourseGroupRepository groupRepo,
                              ParseJobService jobService) {
        this.courseRepo = courseRepo;
        this.sectionRepo = sectionRepo;
        this.groupRepo = groupRepo;
        this.jobService = jobService;
    }

    public List<AdminCourseDto> list(String groupId) {
        List<CourseEntity> courses = (groupId == null || groupId.isBlank())
                ? courseRepo.findAll()
                : courseRepo.findAll().stream()
                        .filter(c -> groupId.equals(c.getGroupId()))
                        .toList();
        return courses.stream().map(c -> toDto(c, false)).toList();
    }

    public AdminCourseDto get(String id) {
        CourseEntity c = courseRepo.findById(UUID.fromString(id))
                .orElseThrow(() -> new BusinessException(404, "课程不存在: " + id));
        return toDto(c, true);
    }

    @Transactional
    public AdminCourseDto create(AdminCourseRequest req) {
        // 校验 group
        if (req.getGroupId() != null && !req.getGroupId().isBlank()) {
            groupRepo.findById(req.getGroupId())
                    .orElseThrow(() -> new BusinessException(404,
                            "大课程不存在: " + req.getGroupId()));
        }

        OffsetDateTime now = OffsetDateTime.now(ZoneId.systemDefault());
        CourseEntity c = new CourseEntity();
        c.setId(UUID.randomUUID());
        // code 留空则自动生成（用 id 前 8 位，和迁移脚本一致）
        String code = (req.getCode() == null || req.getCode().isBlank())
                ? "course-" + c.getId().toString().substring(0, 8)
                : req.getCode().trim();
        // code 全局唯一
        courseRepo.findAll().stream()
                .filter(x -> code.equals(x.getCode()))
                .findFirst()
                .ifPresent(x -> {
                    throw new BusinessException(409, "课程标识 code 已存在：" + code);
                });
        c.setCode(code);
        c.setGroupId(req.getGroupId());
        c.setTitle(req.getTitle());
        c.setDescription(req.getDescription() == null ? "" : req.getDescription());
        c.setCoverUrl(req.getCoverUrl() == null ? "" : req.getCoverUrl());
        c.setCategory(req.getCategory() == null ? "" : req.getCategory());
        c.setLevel(req.getLevel() == null ? "BEGINNER" : req.getLevel());
        c.setTeacher(req.getTeacher() == null ? "" : req.getTeacher());
        c.setSortOrder(req.getSortOrder() == null ? 0 : req.getSortOrder());
        c.setCreatedAt(now);
        c.setUpdatedAt(now);
        courseRepo.save(c);

        // 自动建一个空小节（课程 = 视频 1:1 的现有模型）
        CourseSectionEntity sec = new CourseSectionEntity();
        sec.setId(UUID.randomUUID());
        sec.setCourse(c);
        sec.setTitle("第 1 节");
        sec.setVideoUrl("");
        sec.setDuration(0);
        sec.setOrderIndex(1);
        sectionRepo.save(sec);

        log.info("创建课程 id={} code={} title={}", c.getId(), c.getCode(), c.getTitle());
        return toDto(c, true);
    }

    @Transactional
    public AdminCourseDto update(String id, AdminCourseRequest req) {
        CourseEntity c = courseRepo.findById(UUID.fromString(id))
                .orElseThrow(() -> new BusinessException(404, "课程不存在: " + id));

        if (req.getGroupId() != null && !req.getGroupId().isBlank()) {
            groupRepo.findById(req.getGroupId())
                    .orElseThrow(() -> new BusinessException(404,
                            "大课程不存在: " + req.getGroupId()));
            c.setGroupId(req.getGroupId());
        }
        c.setTitle(req.getTitle());
        if (req.getDescription() != null) c.setDescription(req.getDescription());
        if (req.getCoverUrl() != null) c.setCoverUrl(req.getCoverUrl());
        if (req.getCategory() != null) c.setCategory(req.getCategory());
        if (req.getLevel() != null) c.setLevel(req.getLevel());
        if (req.getTeacher() != null) c.setTeacher(req.getTeacher());
        if (req.getSortOrder() != null) c.setSortOrder(req.getSortOrder());
        c.setUpdatedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        courseRepo.save(c);
        return toDto(c, true);
    }

    @Transactional
    public void delete(String id) {
        CourseEntity c = courseRepo.findById(UUID.fromString(id))
                .orElseThrow(() -> new BusinessException(404, "课程不存在: " + id));

        Optional<ParseJobEntity> active = jobService.latestForCourse(id)
                .filter(ParseJobEntity::isActive);
        if (active.isPresent()) {
            throw new BusinessException(409,
                    "该课程有解析任务进行中，请先取消后再删除。任务 id：" + active.get().getId());
        }

        // 级联删除小节（JPA cascade 已配置），这里显式删一次保证 DB 干净
        List<CourseSectionEntity> secs = sectionRepo.findAll().stream()
                .filter(s -> s.getCourse() != null && s.getCourse().getId().equals(c.getId()))
                .toList();
        sectionRepo.deleteAll(secs);
        courseRepo.delete(c);
        log.info("删除课程 id={} title={}", id, c.getTitle());
    }

    /**
     * 绑定视频到课程的某个小节。
     *
     * <p><b>防重复核心</b>：检查该 videoUrl 是否已被其他小节占用。
     * 这正是解决「反复对同一课程反修改」的数据层保证。
     */
    @Transactional
    public void bindVideo(String courseId, String sectionId, String videoUrl, double duration) {
        CourseEntity c = courseRepo.findById(UUID.fromString(courseId))
                .orElseThrow(() -> new BusinessException(404, "课程不存在: " + courseId));

        // 检查视频是否已被别的课程绑定
        sectionRepo.findAll().stream()
                .filter(s -> videoUrl.equals(s.getVideoUrl()))
                .filter(s -> s.getCourse() != null
                        && !s.getCourse().getId().equals(c.getId()))
                .findFirst()
                .ifPresent(other -> {
                    throw new BusinessException(409,
                            String.format("该视频已绑定到课程「%s」，一个视频不能绑定多个课程。"
                                        + "如果需要改绑，请先从原课程解绑。",
                                    other.getCourse().getTitle()));
                });

        CourseSectionEntity sec = sectionRepo.findAll().stream()
                .filter(s -> s.getId().toString().equals(sectionId))
                .findFirst()
                .orElseThrow(() -> new BusinessException(404, "小节不存在: " + sectionId));

        sec.setVideoUrl(videoUrl);
        sec.setDuration(duration);
        sectionRepo.save(sec);

        c.setUpdatedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        courseRepo.save(c);
        log.info("绑定视频 course={} section={} url={}", courseId, sectionId, videoUrl);
    }

    /**
     * 从课程绑定的视频 URL 反查 Zhiyan 侧的资产 id。
     *
     * <p>约定：后台绑定的 videoUrl 形如 {@code /api/assets/27d926b22460} 或
     * {@code asset://27d926b22460}，从中提取最后的 12 位十六进制 id。
     *
     * <p>为什么不放数据库：资产 id 是 Zhiyan 侧的，Spring 只做代理，
     * 存一份容易和 Zhiyan 不一致。用 URL 约定反查，单一事实源。
     *
     * @return 资产 id；课程未绑定视频时返回 null
     */
    public String resolveAssetId(String courseId) {
        CourseEntity c = courseRepo.findById(UUID.fromString(courseId)).orElse(null);
        if (c == null) {
            return null;
        }
        List<CourseSectionEntity> secs = sectionRepo.findAll().stream()
                .filter(s -> s.getCourse() != null && s.getCourse().getId().equals(c.getId()))
                .sorted((a, b) -> Integer.compare(a.getOrderIndex(), b.getOrderIndex()))
                .toList();
        for (CourseSectionEntity s : secs) {
            String url = s.getVideoUrl();
            if (url == null || url.isBlank()) {
                continue;
            }
            String id = extractAssetId(url);
            if (id != null) {
                return id;
            }
        }
        return null;
    }

    /** 从 URL 里提取 12 位十六进制资产 id。 */
    private static String extractAssetId(String url) {
        java.util.regex.Matcher m =
                java.util.regex.Pattern.compile("([0-9a-f]{12})").matcher(url);
        String last = null;
        while (m.find()) {
            last = m.group(1);
        }
        return last;
    }

    // ---------------------------------------------------------------- 转换

    private AdminCourseDto toDto(CourseEntity c, boolean withSections) {
        AdminCourseDto dto = new AdminCourseDto();
        dto.setId(c.getId().toString());
        dto.setCode(c.getCode());
        dto.setGroupId(c.getGroupId());
        dto.setTitle(c.getTitle());
        dto.setDescription(c.getDescription());
        dto.setCoverUrl(c.getCoverUrl());
        dto.setCategory(c.getCategory());
        dto.setLevel(c.getLevel());
        dto.setTeacher(c.getTeacher());
        dto.setSortOrder(c.getSortOrder());
        dto.setCreatedAt(c.getCreatedAt());
        dto.setUpdatedAt(c.getUpdatedAt());

        if (c.getGroupId() != null) {
            groupRepo.findById(c.getGroupId())
                    .ifPresent(g -> dto.setGroupTitle(g.getTitle()));
        }

        if (withSections) {
            List<CourseSectionEntity> secs = sectionRepo.findAll().stream()
                    .filter(s -> s.getCourse() != null && s.getCourse().getId().equals(c.getId()))
                    .sorted((a, b) -> Integer.compare(a.getOrderIndex(), b.getOrderIndex()))
                    .toList();
            dto.setSections(secs.stream().map(s -> {
                AdminCourseDto.SectionInfo info = new AdminCourseDto.SectionInfo();
                info.setId(s.getId().toString());
                info.setTitle(s.getTitle());
                info.setVideoUrl(s.getVideoUrl());
                info.setDuration(s.getDuration());
                info.setOrderIndex(s.getOrderIndex());
                return info;
            }).toList());
        }

        jobService.latestForCourse(c.getId().toString()).ifPresent(j -> {
            AdminCourseDto.ParseInfo pi = new AdminCourseDto.ParseInfo();
            pi.setJobId(j.getId());
            pi.setStatus(j.getStatus());
            pi.setProgress(j.getProgress());
            pi.setStage(j.getStage());
            pi.setNodeCount(j.getNodeCount());
            pi.setError(j.getError());
            pi.setVersion(j.getVersion());
            pi.setStartedAt(j.getStartedAt());
            pi.setFinishedAt(j.getFinishedAt());
            dto.setLastParse(pi);
        });

        return dto;
    }
}
