package com.digitalhuman.service.admin;

import com.digitalhuman.dto.admin.CourseGroupDto;
import com.digitalhuman.dto.admin.CourseGroupRequest;
import com.digitalhuman.exception.BusinessException;
import com.digitalhuman.model.CourseEntity;
import com.digitalhuman.model.CourseGroupEntity;
import com.digitalhuman.repository.CourseGroupRepository;
import com.digitalhuman.repository.CourseRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.List;
import java.util.UUID;

/** 大课程（分类）管理。 */
@Slf4j
@Service
public class AdminCourseGroupService {

    private final CourseGroupRepository groupRepo;
    private final CourseRepository courseRepo;

    public AdminCourseGroupService(CourseGroupRepository groupRepo, CourseRepository courseRepo) {
        this.groupRepo = groupRepo;
        this.courseRepo = courseRepo;
    }

    public List<CourseGroupDto> list() {
        List<CourseGroupEntity> groups = groupRepo.findAllByOrderBySortOrderAscCreatedAtAsc();
        // 统计每个 group 下的课程数
        List<CourseEntity> allCourses = courseRepo.findAll();
        return groups.stream().map(g -> {
            CourseGroupDto dto = toDto(g);
            long cnt = allCourses.stream()
                    .filter(c -> g.getId().equals(c.getGroupId()))
                    .count();
            dto.setCourseCount(cnt);
            return dto;
        }).toList();
    }

    public CourseGroupDto get(String id) {
        CourseGroupEntity g = groupRepo.findById(id)
                .orElseThrow(() -> new BusinessException(404, "大课程不存在: " + id));
        return toDto(g);
    }

    @Transactional
    public CourseGroupDto create(CourseGroupRequest req) {
        if (groupRepo.existsByTitle(req.getTitle())) {
            throw new BusinessException(409, "已存在同名大课程：" + req.getTitle());
        }
        OffsetDateTime now = OffsetDateTime.now(ZoneId.systemDefault());
        CourseGroupEntity g = new CourseGroupEntity();
        g.setId(UUID.randomUUID().toString());
        g.setTitle(req.getTitle());
        g.setDescription(req.getDescription());
        g.setCoverUrl(req.getCoverUrl());
        g.setSortOrder(req.getSortOrder() == null ? 0 : req.getSortOrder());
        g.setCreatedAt(now);
        g.setUpdatedAt(now);
        groupRepo.save(g);
        log.info("创建大课程 id={} title={}", g.getId(), g.getTitle());
        return toDto(g);
    }

    @Transactional
    public CourseGroupDto update(String id, CourseGroupRequest req) {
        CourseGroupEntity g = groupRepo.findById(id)
                .orElseThrow(() -> new BusinessException(404, "大课程不存在: " + id));
        // 标题改名要检查重名（排除自己）
        groupRepo.findByTitle(req.getTitle()).ifPresent(other -> {
            if (!other.getId().equals(id)) {
                throw new BusinessException(409, "已存在同名大课程：" + req.getTitle());
            }
        });
        g.setTitle(req.getTitle());
        g.setDescription(req.getDescription());
        if (req.getCoverUrl() != null) {
            g.setCoverUrl(req.getCoverUrl());
        }
        if (req.getSortOrder() != null) {
            g.setSortOrder(req.getSortOrder());
        }
        g.setUpdatedAt(OffsetDateTime.now(ZoneId.systemDefault()));
        groupRepo.save(g);
        return toDto(g);
    }

    /** 删除大课程。下面还有课程时拒绝，避免误删。 */
    @Transactional
    public void delete(String id) {
        CourseGroupEntity g = groupRepo.findById(id)
                .orElseThrow(() -> new BusinessException(404, "大课程不存在: " + id));
        long cnt = courseRepo.findAll().stream()
                .filter(c -> id.equals(c.getGroupId()))
                .count();
        if (cnt > 0) {
            throw new BusinessException(409,
                    String.format("该大课程下还有 %d 门课程，请先移出或删除这些课程。", cnt));
        }
        groupRepo.delete(g);
        log.info("删除大课程 id={} title={}", id, g.getTitle());
    }

    private CourseGroupDto toDto(CourseGroupEntity g) {
        CourseGroupDto dto = new CourseGroupDto();
        dto.setId(g.getId());
        dto.setTitle(g.getTitle());
        dto.setDescription(g.getDescription());
        dto.setCoverUrl(g.getCoverUrl());
        dto.setSortOrder(g.getSortOrder());
        dto.setCreatedAt(g.getCreatedAt());
        dto.setUpdatedAt(g.getUpdatedAt());
        return dto;
    }
}
