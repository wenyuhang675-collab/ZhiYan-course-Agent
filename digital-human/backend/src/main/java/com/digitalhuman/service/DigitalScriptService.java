package com.digitalhuman.service;

import com.digitalhuman.dto.DigitalScriptDto;
import com.digitalhuman.model.CourseEntity;
import com.digitalhuman.model.DigitalScriptEntity;
import com.digitalhuman.repository.CourseRepository;
import com.digitalhuman.repository.DigitalScriptRepository;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;

@Service
public class DigitalScriptService {

    private final DigitalScriptRepository digitalScriptRepository;
    private final CourseRepository courseRepository;

    public DigitalScriptService(DigitalScriptRepository digitalScriptRepository,
                                CourseRepository courseRepository) {
        this.digitalScriptRepository = digitalScriptRepository;
        this.courseRepository = courseRepository;
    }

    public List<DigitalScriptDto> getScriptsByCourse(UUID courseId) {
        return digitalScriptRepository.findByCourse_IdOrderByTimestampSecondsAsc(courseId).stream()
                .map(this::toDto)
                .collect(Collectors.toList());
    }

    public List<DigitalScriptDto> upsertScripts(UUID courseId, List<DigitalScriptDto> scripts) {
        CourseEntity course = courseRepository.findById(courseId)
                .orElseThrow(() -> new IllegalArgumentException("课程不存在"));
        digitalScriptRepository.deleteAll(
                digitalScriptRepository.findByCourse_IdOrderByTimestampSecondsAsc(courseId)
        );
        List<DigitalScriptEntity> entities = scripts.stream()
                .map(dto -> toEntity(dto, course))
                .collect(Collectors.toList());
        return digitalScriptRepository.saveAll(entities).stream()
                .map(this::toDto)
                .collect(Collectors.toList());
    }

    private DigitalScriptDto toDto(DigitalScriptEntity entity) {
        return DigitalScriptDto.builder()
                .id(entity.getId())
                .courseId(entity.getCourse().getId())
                .timestamp(entity.getTimestampSeconds())
                .message(entity.getContent())
                .speaker(entity.getSpeaker())
                .source(entity.getSource())
                .build();
    }

    private DigitalScriptEntity toEntity(DigitalScriptDto dto, CourseEntity course) {
        DigitalScriptEntity entity = new DigitalScriptEntity();
        entity.setCourse(course);
        entity.setTimestampSeconds(dto.getTimestamp());
        entity.setContent(dto.getMessage());
        entity.setSpeaker(dto.getSpeaker());
        entity.setSource(dto.getSource());
        return entity;
    }
}

