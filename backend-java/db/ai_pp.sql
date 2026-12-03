/*
 Navicat Premium Data Transfer

 Source Server         : sql3
 Source Server Type    : MySQL
 Source Server Version : 80019
 Source Host           : localhost:3306
 Source Schema         : ai_pp

 Target Server Type    : MySQL
 Target Server Version : 80019
 File Encoding         : 65001

 Date: 01/04/2026 13:53:29
*/

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- Table structure for course_sections
-- ----------------------------
DROP TABLE IF EXISTS `course_sections`;
CREATE TABLE `course_sections`  (
  `id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'uuid()',
  `course_id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `title` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `video_url` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `duration` double NOT NULL,
  `order_index` int(0) NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `uq_section_order`(`course_id`, `order_index`) USING BTREE,
  CONSTRAINT `fk_sections_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE ON UPDATE RESTRICT
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_unicode_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of course_sections
-- ----------------------------
INSERT INTO `course_sections` VALUES ('276ea3df-bfc7-11f0-a078-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', '操作系统', 'http://jwroom.oss-cn-beijing.aliyuncs.com/%5B1%5D--%E8%80%83%E7%82%B91_%E6%93%8D%E4%BD%9C%E7%B3%BB%E7%BB%9F%E7%9A%84%E6%A6%82%E5%BF%B5%E3%80%81%E7%89%B9%E5%BE%81%E5%92%8C%E5%8A%9F%E8%83%BD.mp4', 3.1, 1);
INSERT INTO `course_sections` VALUES ('48d7547b-c52f-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', '操作系统', 'http://jwroom.oss-cn-beijing.aliyuncs.com/%E8%A7%86%E9%A2%91/%5B012%5D--2.1.1%2B2.1.2%20%E8%BF%9B%E7%A8%8B%E7%9A%84%E6%A6%82%E5%BF%B5%E3%80%81%E7%BB%84%E6%88%90%E3%80%81%E7%89%B9%E5%BE%81.mp4', 6.2, 1);
INSERT INTO `course_sections` VALUES ('811f387d-c534-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', '操作系统', 'http://jwroom.oss-cn-beijing.aliyuncs.com/%E8%A7%86%E9%A2%91/%5B034%5D--2.3.5_1_1%20%E7%94%9F%E4%BA%A7%E8%80%85-%E6%B6%88%E8%B4%B9%E8%80%85%E9%97%AE%E9%A2%98.mp4', 16.1, 1);
INSERT INTO `course_sections` VALUES ('ab45de01-c534-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', '操作系统', 'http://jwroom.oss-cn-beijing.aliyuncs.com/%E8%A7%86%E9%A2%91/%5B039%5D--2.4.1%20%E6%AD%BB%E9%94%81%E7%9A%84%E6%A6%82%E5%BF%B5.mp4', 17.2, 1);
INSERT INTO `course_sections` VALUES ('b94c4bf8-c52f-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', '操作系统', 'http://jwroom.oss-cn-beijing.aliyuncs.com/%E8%A7%86%E9%A2%91/%5B028%5D--2.3.1%20%E5%90%8C%E6%AD%A5%E4%B8%8E%E4%BA%92%E6%96%A5%E7%9A%84%E5%9F%BA%E6%9C%AC%E6%A6%82%E5%BF%B5.mp4', 12.45, 1);

-- ----------------------------
-- Table structure for courses
-- ----------------------------
DROP TABLE IF EXISTS `courses`;
CREATE TABLE `courses`  (
  `id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'uuid()',
  `title` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `cover_url` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `category` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `level` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `teacher` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(0) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_unicode_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of courses
-- ----------------------------
INSERT INTO `courses` VALUES ('6720d5d5-c534-11f0-bbfe-d4939027e4ff', '生产者消费者问题', 'AI 数字人操作系统课程', 'http://jwroom.oss-cn-beijing.aliyuncs.com/%E7%94%9F%E4%BA%A7%E8%80%85%E6%B6%88%E8%B4%B9%E8%80%85%E9%97%AE%E9%A2%98.png', '生产者消费者问题', '基础', '北华小研', '2025-11-19 18:42:16');
INSERT INTO `courses` VALUES ('764d1773-c52f-11f0-bbfe-d4939027e4ff', '进程同步互斥', 'AI 数字人操作系统课程', 'http://jwroom.oss-cn-beijing.aliyuncs.com/%E8%BF%9B%E7%A8%8B%E5%90%8C%E6%AD%A5%E4%BA%92%E6%96%A5.png', '进程同步互斥', '基础', '北华小研', '2025-11-19 18:07:56');
INSERT INTO `courses` VALUES ('8959e440-c534-11f0-bbfe-d4939027e4ff', '死锁', 'AI 数字人操作系统课程', 'http://jwroom.oss-cn-beijing.aliyuncs.com/%E6%AD%BB%E9%94%81%E6%A6%82%E5%BF%B5.png', '死锁概念', '基础', '北华小研', '2025-11-19 18:43:59');
INSERT INTO `courses` VALUES ('cfc23b28-bfb9-11f0-a078-d4939027e4ff', 'AI 数字人操作系统课程', 'AI 数字人操作系统课程', 'http://jwroom.oss-cn-beijing.aliyuncs.com/ScreenShot_2025-11-14_185328_825.png', '计算机操作系统', '基础', '北华小研', '2025-11-12 19:22:02');
INSERT INTO `courses` VALUES ('ef0884f8-c52e-11f0-bbfe-d4939027e4ff', ' 进程管理', 'AI 数字人操作系统课程', 'http://jwroom.oss-cn-beijing.aliyuncs.com/%E8%BF%9B%E7%A8%8B%E7%AE%A1%E7%90%86.png', ' 进程的概念、组成、特征', '基础', '北华小研', '2025-11-19 18:04:37');

-- ----------------------------
-- Table structure for digital_scripts
-- ----------------------------
DROP TABLE IF EXISTS `digital_scripts`;
CREATE TABLE `digital_scripts`  (
  `id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'uuid()',
  `course_id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `timestamp_seconds` double NOT NULL,
  `content` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `speaker` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `source` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `metadata` json,
  `created_at` datetime(0) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `idx_script_course_time`(`course_id`, `timestamp_seconds`) USING BTREE,
  CONSTRAINT `fk_script_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE ON UPDATE RESTRICT
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_unicode_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of digital_scripts
-- ----------------------------
INSERT INTO `digital_scripts` VALUES ('107ae077-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 0, '同学们好！今天我们学习操作系统中进程管理的核心问题——进程同步与互斥。在多进程并发执行的环境中，同步与互斥是保证系统稳定运行的关键。', '北华小研', 'manual', '{\"topic\": \"课程引入\", \"emotion\": \"engaged\", \"keywords\": [\"进程同步\", \"进程互斥\", \"并发\"]}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107ae6ec-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 30, '首先看进程互斥。互斥是指多个进程在访问同一临界资源时，必须保证只有一个进程能进入临界区执行，其他进程需等待。比如多个进程同时访问打印机，必须排队使用，否则会导致打印内容错乱。', '北华小研', 'manual', '{\"topic\": \"进程互斥\", \"keywords\": [\"临界资源\", \"临界区\", \"排队访问\"], \"importance\": \"high\"}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107ae7bf-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 90, '再看进程同步。同步是指多个进程按预定顺序执行，协调它们的执行节奏。比如一个进程A负责生产数据，另一个进程B负责消费数据，B必须等待A生产完数据后才能执行，这就是同步关系。', '北华小研', 'auto', '{\"topic\": \"进程同步\", \"keywords\": [\"预定顺序\", \"执行节奏\", \"生产消费\"], \"importance\": \"high\"}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107ae85c-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 150, '注意啦！同步和互斥既有区别又有联系。区别：互斥是解决资源竞争问题，同步是解决进程间协作问题。联系：同步中往往包含互斥，比如生产消费中，访问数据缓冲区时需要互斥。', '北华小研', 'manual', '{\"topic\": \"同步与互斥关系\", \"keywords\": [\"资源竞争\", \"进程协作\", \"包含关系\"]}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107ae8fc-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 210, '为了实现互斥，临界区管理必须遵循四个原则：1.空闲让进：临界区空闲时，允许一个进程进入；2.忙则等待：临界区被占用时，其他进程必须等待；3.有限等待：等待的进程不能无限期等待；4.让权等待：等待的进程应释放CPU，避免忙等。', '北华小研', 'auto', '{\"topic\": \"临界区管理原则\", \"keywords\": [\"空闲让进\", \"忙则等待\", \"有限等待\", \"让权等待\"]}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107aea00-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 300, '信号量是实现同步互斥的常用工具。它是一个整型变量，通过P操作（wait）和V操作（signal）来控制。P操作：信号量减1，若结果小于0，进程阻塞；V操作：信号量加1，若结果小于等于0，唤醒一个阻塞进程。', '北华小研', 'manual', '{\"topic\": \"信号量\", \"keywords\": [\"P操作\", \"V操作\", \"整型变量\"], \"reference\": \"Dijkstra提出\"}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107b02b1-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 390, '用信号量实现互斥很简单。定义一个信号量S，初始值为1。每个进程访问临界区前执行P(S)，退出后执行V(S)。这样就能保证同一时间只有一个进程进入临界区，实现互斥。', '北华小研', 'auto', '{\"topic\": \"信号量实现互斥\", \"keywords\": [\"初始值1\", \"P(S)进入\", \"V(S)退出\"]}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107b03af-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 450, '信号量也能实现同步。比如生产消费问题中，定义信号量empty（空闲缓冲区数量，初始为n）和full（已用缓冲区数量，初始为0）。生产者进程先P(empty)，生产后V(full)；消费者进程先P(full)，消费后V(empty)，实现同步。', '北华小研', 'manual', '{\"topic\": \"信号量实现同步\", \"keywords\": [\"生产消费\", \"empty\", \"full\"]}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107b0483-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 510, '生产者消费者问题是最经典的同步问题。生产者不断生产产品放入缓冲区，消费者不断从缓冲区取出产品消费。需要解决互斥（访问缓冲区）和同步（生产者不能往满缓冲区放，消费者不能从空缓冲区取）问题。', '北华小研', 'auto', '{\"topic\": \"经典同步问题\", \"keywords\": [\"缓冲区\", \"互斥\", \"同步\"], \"sub_topic\": \"生产者消费者\"}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107b05c4-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 570, '另一个经典问题是哲学家进餐问题。五个哲学家围坐餐桌，每人左右各有一根筷子，需要两根筷子才能进餐。如何设计算法，让哲学家既能正常进餐，又避免死锁？这需要用到互斥和同步机制。', '北华小研', 'manual', '{\"topic\": \"经典同步问题\", \"keywords\": [\"筷子\", \"死锁\", \"算法设计\"], \"sub_topic\": \"哲学家进餐\"}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107b0657-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 630, '管程是另一种实现同步互斥的工具，它把共享资源和对资源的操作封装在一起，避免了信号量操作的分散性。管程内部有条件变量，用于进程的等待和唤醒，比信号量更安全、更易使用。', '北华小研', 'auto', '{\"topic\": \"管程\", \"keywords\": [\"封装\", \"条件变量\", \"安全\"]}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('107b06f5-c536-11f0-bbfe-d4939027e4ff', '764d1773-c52f-11f0-bbfe-d4939027e4ff', 690, '今天我们学习了进程同步与互斥的概念、区别与联系，临界区管理原则，以及信号量、管程等实现工具，还介绍了经典的同步问题。这些知识是理解操作系统并发控制的基础。下节课我们将学习内存管理的核心技术，同学们再见！', '北华小研', 'manual', '{\"topic\": \"课程总结\", \"emotion\": \"friendly\", \"keywords\": [\"并发控制\", \"内存管理\"], \"next_lesson\": \"内存管理技术\"}', '2025-11-19 18:54:04');
INSERT INTO `digital_scripts` VALUES ('41440a1c-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 0, '欢迎学习计算机操作系统核心知识点课程，我是您的AI助教北华小研。', '北华小研', 'auto', '{\"emotion\": \"happy\", \"confidence\": 0.95}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('41441161-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 30, '计算机操作系统是管理计算机硬件与软件资源的系统软件，也是用户与计算机硬件之间的接口。', '北华小研', 'manual', '{\"topic\": \"操作系统概念\", \"keywords\": [\"系统软件\", \"硬件管理\", \"软件资源\", \"用户接口\"]}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('414412ca-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 60, '操作系统第一个核心特征是并发，多个程序在同一时间段内交替执行，宏观上看似同时运行。', '北华小研', 'auto', '{\"topic\": \"核心特征\", \"sub_topic\": \"并发\", \"importance\": \"high\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('41441371-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 75, '第二个核心特征是共享，系统中的硬件、软件资源可被多个用户或程序共同使用。', '北华小研', 'auto', '{\"topic\": \"核心特征\", \"sub_topic\": \"共享\", \"importance\": \"high\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('41441411-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 90, '第三个核心特征是虚拟，通过技术将物理资源抽象为多个逻辑资源，比如单CPU虚拟为多逻辑CPU。', '北华小研', 'auto', '{\"topic\": \"核心特征\", \"sub_topic\": \"虚拟\", \"importance\": \"high\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('414414e5-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 105, '第四个核心特征是异步，程序执行走走停停但最终能完成功能，执行节奏由系统调度决定。', '北华小研', 'auto', '{\"topic\": \"核心特征\", \"sub_topic\": \"异步\", \"importance\": \"high\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('4144157a-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 120, '操作系统首要功能是进程管理，负责程序的启动、调度、终止，协调进程间资源竞争与通信。', '北华小研', 'manual', '{\"topic\": \"主要功能\", \"keywords\": [\"程序调度\", \"进程通信\"], \"sub_topic\": \"进程管理\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('41441610-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 135, '第二个主要功能是存储器管理，负责内存分配、回收、地址映射及虚拟内存管理。', '北华小研', 'manual', '{\"topic\": \"主要功能\", \"keywords\": [\"内存分配\", \"虚拟内存\"], \"sub_topic\": \"存储器管理\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('414416e4-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 150, '第三个主要功能是设备管理，控制各类外部设备，提供设备驱动接口，比如管理键盘、硬盘、打印机。', '北华小研', 'auto', '{\"topic\": \"主要功能\", \"keywords\": [\"外部设备\", \"驱动接口\"], \"sub_topic\": \"设备管理\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('41441779-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 165, '第四个主要功能是文件管理，负责文件的创建、删除、读写、查找，管理存储位置和访问权限。', '北华小研', 'auto', '{\"topic\": \"主要功能\", \"keywords\": [\"文件操作\", \"权限管理\"], \"sub_topic\": \"文件管理\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('4144180a-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 180, '第五个主要功能是用户接口管理，提供命令行、图形用户接口（GUI）等操作界面。', '北华小研', 'auto', '{\"topic\": \"主要功能\", \"keywords\": [\"命令行\", \"GUI\"], \"sub_topic\": \"用户接口管理\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('41441883-c14a-11f0-b522-d4939027e4ff', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 190, '以上就是操作系统的核心概念、特征和功能，感谢学习，下节课将深入讲解进程调度机制！', '北华小研', 'auto', '{\"emotion\": \"grateful\", \"next_lesson\": \"进程调度机制详解\"}', '2025-11-14 19:08:31');
INSERT INTO `digital_scripts` VALUES ('59c156e4-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 0, '同学们好！今天我们深入剖析操作系统中的经典同步问题——生产者消费者问题。这个问题是理解进程同步与互斥的绝佳案例，也是面试高频考点哦！', '北华小研', 'manual', '{\"topic\": \"课程引入\", \"emotion\": \"engaged\", \"keywords\": [\"生产者消费者\", \"同步问题\", \"面试考点\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c15c9e-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 30, '首先，我们明确问题场景：有一群生产者进程负责生产产品，放入一个固定大小的缓冲区；还有一群消费者进程负责从缓冲区取出产品消费。核心需求是：缓冲区满时生产者不能放产品，缓冲区空时消费者不能取产品，且同一时间只有一个进程访问缓冲区。', '北华小研', 'manual', '{\"topic\": \"问题定义\", \"keywords\": [\"生产者\", \"消费者\", \"缓冲区\", \"核心需求\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c15d82-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 90, '这个问题的本质是解决两个核心问题：一是**互斥**，即多个进程访问缓冲区时必须互斥（避免同时操作导致数据错乱）；二是**同步**，即生产者和消费者之间的执行顺序协调（生产者不能往满缓冲区放，消费者不能从空缓冲区取）。', '北华小研', 'auto', '{\"topic\": \"问题本质\", \"keywords\": [\"互斥\", \"同步\", \"顺序协调\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c15e32-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 150, '要解决这个问题，我们可以使用信号量工具。设计三个信号量：1. mutex（互斥信号量，初始值1），保证访问缓冲区的互斥；2. empty（同步信号量，初始值为缓冲区大小n），表示空闲缓冲区数量；3. full（同步信号量，初始值0），表示已用缓冲区数量。', '北华小研', 'manual', '{\"topic\": \"解决方案思路\", \"keywords\": [\"信号量\", \"mutex\", \"empty\", \"full\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c15ed5-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 210, '我们先看生产者进程的实现逻辑：第一步，生产者生产一个产品（这是模拟操作，实际中可能是读取文件、计算数据等）；第二步，执行P(empty)操作，申请一个空闲缓冲区（如果empty为0，生产者阻塞）；第三步，执行P(mutex)操作，申请访问缓冲区的权限（互斥）；第四步，将产品放入缓冲区；第五步，执行V(mutex)操作，释放缓冲区访问权限；第六步，执行V(full)操作，通知消费者缓冲区有新产品。', '北华小研', 'manual', '{\"topic\": \"生产者实现\", \"keywords\": [\"P(empty)\", \"P(mutex)\", \"V(mutex)\", \"V(full)\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c15f8f-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 330, '再看消费者进程的实现逻辑：第一步，执行P(full)操作，申请一个已用缓冲区（如果full为0，消费者阻塞）；第二步，执行P(mutex)操作，申请访问缓冲区的权限；第三步，从缓冲区取出一个产品；第四步，执行V(mutex)操作，释放缓冲区访问权限；第五步，执行V(empty)操作，通知生产者缓冲区有空闲位置；第六步，消费者消费产品（模拟操作，实际中可能是显示数据、写入文件等）。', '北华小研', 'auto', '{\"topic\": \"消费者实现\", \"keywords\": [\"P(full)\", \"P(mutex)\", \"V(mutex)\", \"V(empty)\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c1608e-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 450, '这里有几个关键细节需要注意：1. P操作的顺序不能颠倒：生产者必须先P(empty)再P(mutex)，消费者必须先P(full)再P(mutex)，否则可能导致死锁；2. V操作的顺序可以颠倒，因为V操作是释放资源，不会导致阻塞；3. mutex信号量的作用是保证缓冲区访问的互斥，避免多个进程同时读写缓冲区。', '北华小研', 'manual', '{\"topic\": \"关键细节\", \"keywords\": [\"P操作顺序\", \"V操作顺序\", \"死锁\", \"互斥\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c1614b-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 540, '我们举个例子验证一下：假设缓冲区大小n=2，初始时empty=2，full=0，mutex=1。第一个生产者生产产品后，P(empty)使empty=1，P(mutex)使mutex=0，放入产品后V(mutex)使mutex=1，V(full)使full=1。此时消费者可以执行P(full)（full=0），P(mutex)（mutex=0），取出产品后V(mutex)（mutex=1），V(empty)（empty=2）。整个过程完全符合预期！', '北华小研', 'auto', '{\"topic\": \"举例验证\", \"keywords\": [\"缓冲区大小\", \"信号量变化\", \"执行流程\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c1968e-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 630, '再分析几个边界情况：1. 缓冲区满时（empty=0），生产者执行P(empty)会阻塞，直到消费者取出产品释放empty；2. 缓冲区空时（full=0），消费者执行P(full)会阻塞，直到生产者放入产品释放full；3. 多个生产者或多个消费者时，信号量机制依然能保证互斥和同步，因为信号量是进程间共享的全局变量。', '北华小研', 'manual', '{\"topic\": \"边界情况\", \"keywords\": [\"缓冲区满\", \"缓冲区空\", \"多生产者多消费者\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c197a9-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 720, '除了信号量，我们还可以用管程实现生产者消费者问题。管程把缓冲区和对缓冲区的操作（放入、取出）封装在一起，内部定义两个条件变量：not_full（表示缓冲区未满）和not_empty（表示缓冲区未空）。生产者进程调用管程的put方法时，若缓冲区满则等待not_full；消费者调用get方法时，若缓冲区空则等待not_empty。管程的互斥性由编译器保证，无需手动管理mutex信号量。', '北华小研', 'auto', '{\"topic\": \"管程实现\", \"keywords\": [\"管程\", \"条件变量\", \"put方法\", \"get方法\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c1987c-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 810, '对比信号量和管程的实现：信号量更底层，灵活性高，但需要手动管理P/V操作的顺序，容易出错；管程更高级，封装性好，互斥性由编译器保证，使用更安全、更简洁。实际应用中，管程是更推荐的实现方式，比如Java中的BlockingQueue就是基于管程思想实现的。', '北华小研', 'manual', '{\"topic\": \"实现对比\", \"keywords\": [\"信号量\", \"管程\", \"灵活性\", \"安全性\", \"BlockingQueue\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c19955-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 870, '生产者消费者问题不仅是理论模型，在实际开发中有很多应用场景。比如：1. 消息队列（生产者发送消息，消费者处理消息）；2. 线程池（任务提交者是生产者，线程池中的线程是消费者）；3. 缓冲区管理（如IO缓冲区、网络数据缓冲区）。理解这个问题，能帮助你更好地设计高并发系统。', '北华小研', 'auto', '{\"topic\": \"应用场景\", \"keywords\": [\"消息队列\", \"线程池\", \"缓冲区管理\", \"高并发系统\"]}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('59c19a04-c536-11f0-bbfe-d4939027e4ff', '6720d5d5-c534-11f0-bbfe-d4939027e4ff', 930, '今天我们详细学习了生产者消费者问题的定义、信号量实现、管程实现、关键细节和应用场景。这个问题是进程同步与互斥的经典案例，希望大家能熟练掌握。下节课我们将学习另一个经典同步问题——哲学家进餐问题，同学们再见！', '北华小研', 'manual', '{\"topic\": \"课程总结\", \"emotion\": \"friendly\", \"keywords\": [\"经典案例\", \"进程同步互斥\", \"哲学家进餐问题\"], \"next_lesson\": \"哲学家进餐问题\"}', '2025-11-19 18:56:07');
INSERT INTO `digital_scripts` VALUES ('95f5de21-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 0, '同学们好！今天我们深入学习操作系统的核心概念——进程。进程是操作系统资源分配和调度的基本单位，理解它才能掌握系统运行的底层逻辑。', '北华小研', 'manual', '{\"topic\": \"课程引入\", \"emotion\": \"engaged\", \"keywords\": [\"进程\", \"操作系统核心\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f5e4b8-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 30, '进程是程序在计算机中的一次执行过程。简单说，当你双击打开浏览器，操作系统就会为浏览器创建一个进程，分配内存、CPU等资源，直到你关闭浏览器，进程才会终止。', '北华小研', 'manual', '{\"topic\": \"进程概念\", \"keywords\": [\"程序执行\", \"资源分配\"], \"importance\": \"high\"}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f5e5ac-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 90, '注意啦！进程和程序可不一样。程序是静态的代码集合，比如你电脑里的Word安装文件；而进程是动态的，有生命周期，会经历创建、运行、等待、终止等状态。', '北华小研', 'auto', '{\"topic\": \"进程与程序区别\", \"keywords\": [\"静态\", \"动态\", \"生命周期\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f5e6ca-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 120, '每个进程都有一个\"身份证\"——进程控制块（PCB）。PCB是操作系统管理进程的核心数据结构，包含进程ID、状态、程序计数器、寄存器值、内存指针等关键信息。', '北华小研', 'manual', '{\"topic\": \"进程组成\", \"keywords\": [\"进程控制块\", \"数据结构\"], \"sub_topic\": \"PCB\"}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f5e760-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 210, '除了PCB，进程还包括程序段和数据段。程序段存放进程执行的代码，比如浏览器渲染网页的逻辑；数据段存放进程运行时使用的数据，比如你正在编辑的文档内容。', '北华小研', 'auto', '{\"topic\": \"进程组成\", \"keywords\": [\"代码\", \"数据\"], \"sub_topic\": \"程序段和数据段\"}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f5e7ee-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 270, '简单记：进程=PCB+程序段+数据段。PCB是\"管理核心\"，程序段是\"执行逻辑\"，数据段是\"运行原料\"，三者结合才能让进程正常工作。', '北华小研', 'auto', '{\"topic\": \"进程组成总结\", \"keywords\": [\"管理核心\", \"执行逻辑\", \"运行原料\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f5fc1b-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 300, '进程的第一个特征是动态性。进程会随着程序的执行而不断变化，比如从等待CPU资源的\"就绪态\"，切换到占用CPU运行的\"运行态\"，再到等待I/O完成的\"阻塞态\"。', '北华小研', 'manual', '{\"topic\": \"进程特征\", \"keywords\": [\"状态切换\", \"就绪态\", \"运行态\", \"阻塞态\"], \"sub_topic\": \"动态性\"}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f5fd9e-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 345, '第二个特征是并发性。操作系统能同时运行多个进程，比如你一边用浏览器看视频，一边用微信聊天，这两个进程就是并发执行的。注意，并发不是真正的同时，而是CPU快速切换执行。', '北华小研', 'auto', '{\"topic\": \"进程特征\", \"keywords\": [\"多进程\", \"CPU切换\"], \"sub_topic\": \"并发性\"}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f5fee3-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 405, '第三个特征是独立性。进程是操作系统资源分配的基本单位，每个进程都有自己独立的内存空间、CPU时间片等资源，互不干扰。比如你关闭微信，不会影响浏览器的运行。', '北华小研', 'manual', '{\"topic\": \"进程特征\", \"keywords\": [\"资源分配\", \"独立空间\"], \"sub_topic\": \"独立性\"}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f5ffee-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 450, '第四个特征是异步性。进程的执行是\"走走停停\"的，比如浏览器进程在等待网络加载时会暂停，等数据到达后再继续执行。但操作系统会通过调度保证进程最终能完成任务。', '北华小研', 'auto', '{\"topic\": \"进程特征\", \"keywords\": [\"走走停停\", \"调度\"], \"sub_topic\": \"异步性\"}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f6024c-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 510, '总结一下进程的四大特征：动态性（有生命周期）、并发性（多进程同时执行）、独立性（资源独立）、异步性（执行断断续续）。', '北华小研', 'auto', '{\"topic\": \"进程特征总结\", \"keywords\": [\"动态性\", \"并发性\", \"独立性\", \"异步性\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f6030a-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 540, '进程在生命周期中会经历多种状态转换。比如：进程被创建后进入就绪态，等待CPU调度；CPU空闲时，调度程序选中一个就绪进程，切换到运行态；运行中的进程需要等待I/O时，进入阻塞态；I/O完成后，又回到就绪态；进程执行完毕，进入终止态。', '北华小研', 'manual', '{\"topic\": \"进程状态转换\", \"keywords\": [\"就绪态\", \"运行态\", \"阻塞态\", \"终止态\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f603a8-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 630, '操作系统通过进程控制原语管理进程，比如创建进程（fork）、终止进程（exit）、阻塞进程（block）、唤醒进程（wakeup）等。这些原语是操作系统内核的核心功能。', '北华小研', 'auto', '{\"topic\": \"进程控制\", \"keywords\": [\"原语\", \"创建\", \"终止\", \"阻塞\", \"唤醒\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f60425-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 690, '进程调度是操作系统的\"交通警察\"，负责从就绪队列中选择进程分配CPU。常见的调度算法有先来先服务（FCFS）、短作业优先（SJF）、时间片轮转（RR）等。', '北华小研', 'manual', '{\"topic\": \"进程调度\", \"keywords\": [\"调度算法\", \"FCFS\", \"SJF\", \"RR\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f604a1-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 750, '多个进程之间需要协作时，就需要进程通信（IPC）。常见的IPC方式有管道、消息队列、共享内存、信号量等。比如你用QQ发送文件，就是通过进程通信实现的。', '北华小研', 'auto', '{\"topic\": \"进程通信\", \"keywords\": [\"IPC\", \"管道\", \"消息队列\", \"共享内存\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f60556-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 810, '进程并发执行时可能出现死锁问题。死锁是指多个进程互相等待对方释放资源，导致都无法继续执行。比如进程A占用打印机，等待扫描仪；进程B占用扫描仪，等待打印机，就会形成死锁。', '北华小研', 'manual', '{\"topic\": \"死锁\", \"keywords\": [\"互相等待\", \"资源竞争\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f60602-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 870, '为了避免死锁，操作系统会采取预防措施，比如按顺序分配资源、限制进程申请资源的数量等。也可以通过银行家算法等策略动态避免死锁。', '北华小研', 'auto', '{\"topic\": \"死锁预防与避免\", \"keywords\": [\"银行家算法\", \"资源分配策略\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f60685-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 930, '今天我们系统学习了进程的概念、组成、特征，以及进程状态转换、调度、通信和死锁等核心知识。进程是操作系统的基础，理解这些内容能帮助你更好地掌握后续的内存管理、文件系统等知识点。', '北华小研', 'manual', '{\"topic\": \"课程总结\", \"keywords\": [\"进程核心知识\", \"后续学习\"]}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('95f62913-c535-11f0-bbfe-d4939027e4ff', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 1020, '课后思考：为什么说进程是操作系统资源分配的基本单位？下节课我们将学习内存管理的核心技术——分页和分段。同学们再见！', '北华小研', 'auto', '{\"topic\": \"课后思考与预告\", \"emotion\": \"friendly\", \"keywords\": [\"资源分配单位\", \"内存管理\"], \"next_lesson\": \"分页和分段技术\"}', '2025-11-19 18:50:38');
INSERT INTO `digital_scripts` VALUES ('9d80298a-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 0, '同学们好！今天我们来学习操作系统中一个非常重要的概念——死锁。死锁是多进程并发执行时可能出现的严重问题，理解它的产生原因和解决方法，对设计稳定的系统至关重要。', '北华小研', 'manual', '{\"topic\": \"课程引入\", \"emotion\": \"engaged\", \"keywords\": [\"死锁\", \"并发\", \"系统稳定\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d802ecb-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 30, '那么，什么是死锁呢？死锁是指多个进程在并发执行过程中，互相等待对方释放已经占有的资源，导致所有进程都无法继续执行的状态。比如：进程A占用了打印机，等待扫描仪；进程B占用了扫描仪，等待打印机，这时A和B就陷入了死锁。', '北华小研', 'manual', '{\"topic\": \"死锁定义\", \"example\": \"打印机和扫描仪\", \"keywords\": [\"互相等待\", \"资源\", \"无法执行\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d802fe4-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 90, '我们再举一个更具体的例子：假设系统中有两个进程P1和P2，两个资源R1和R2。P1先申请并获得R1，然后申请R2；而P2先申请并获得R2，然后申请R1。此时，P1等待R2，P2等待R1，两者互相等待，无法推进，形成死锁。', '北华小研', 'auto', '{\"topic\": \"死锁示例\", \"keywords\": [\"进程P1\", \"进程P2\", \"资源R1\", \"资源R2\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d8030ad-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 150, '死锁的产生必须同时满足四个必要条件，缺一不可：1. 互斥条件：资源只能被一个进程占用；2. 占有并等待条件：进程已经占有部分资源，又在等待其他资源；3. 不可剥夺条件：资源不能被强行剥夺，只能由占有者主动释放；4. 循环等待条件：多个进程形成环形等待链，每个进程都在等待下一个进程占有的资源。', '北华小研', 'manual', '{\"topic\": \"死锁必要条件\", \"keywords\": [\"互斥\", \"占有并等待\", \"不可剥夺\", \"循环等待\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d80315c-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 240, '我们来深入理解这四个条件：互斥是资源的固有属性，比如打印机同一时间只能打印一个文档；占有并等待是进程的动态行为，比如你打开了Word文档（占有内存资源），又在等待打开Excel文档（等待另一个资源）；不可剥夺保证了资源使用的安全性，避免进程正在使用的资源被突然夺走；循环等待是死锁的外在表现，比如P1等P2的资源，P2等P3的资源，P3等P1的资源。', '北华小研', 'auto', '{\"topic\": \"必要条件理解\", \"keywords\": [\"资源属性\", \"进程行为\", \"安全性\", \"环形等待链\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d803204-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 300, '针对死锁，操作系统有四种处理策略：1. 预防死锁：破坏死锁产生的一个或多个必要条件；2. 避免死锁：在资源分配时进行预判，避免系统进入可能死锁的状态；3. 检测死锁：允许死锁发生，但及时检测并采取措施；4. 解除死锁：当死锁发生后，通过某种方式解除死锁。', '北华小研', 'manual', '{\"topic\": \"死锁处理策略\", \"keywords\": [\"预防\", \"避免\", \"检测\", \"解除\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d8032c4-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 390, '死锁预防的核心是破坏四个必要条件之一。比如：破坏互斥条件——将独占资源改为共享资源（如采用SPOOLing技术将打印机改为共享设备）；破坏占有并等待条件——要求进程一次性申请所有所需资源，或释放已占有资源后再申请新资源；破坏不可剥夺条件——允许操作系统在必要时剥夺进程的资源（如优先级高的进程可以剥夺优先级低的进程的资源）；破坏循环等待条件——对资源进行编号，要求进程按编号顺序申请资源。', '北华小研', 'auto', '{\"topic\": \"死锁预防\", \"keywords\": [\"SPOOLing技术\", \"一次性申请\", \"资源剥夺\", \"资源编号\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d80336a-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 480, '死锁避免不预先破坏条件，而是在资源分配时通过算法判断是否会导致死锁。最经典的是银行家算法，它模拟银行放贷的思路，检查每次资源分配后系统是否仍处于安全状态（即存在一个序列，使所有进程都能顺利完成）。如果是安全状态，则分配资源；否则，拒绝分配。', '北华小研', 'manual', '{\"topic\": \"死锁避免\", \"keywords\": [\"银行家算法\", \"安全状态\", \"资源分配检查\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d803422-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 570, '我们简单看一个银行家算法的示例：假设系统有3个进程P1、P2、P3，3类资源R1（3个）、R2（3个）、R3（2个）。各进程的最大需求、已分配和剩余需求如下表所示...（此处省略具体表格，实际讲解时会配合PPT展示）。当P1申请1个R1和1个R3时，银行家算法会检查分配后是否存在安全序列，若存在则分配。', '北华小研', 'auto', '{\"topic\": \"银行家算法示例\", \"keywords\": [\"最大需求\", \"已分配\", \"剩余需求\", \"安全序列\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d8034be-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 630, '死锁检测允许死锁发生，但需要定期检测系统状态。常用的检测算法是资源分配图化简法：将进程和资源表示为节点，申请和分配关系表示为边，通过化简资源分配图，若化简后仍存在孤立的进程节点，则说明发生了死锁。检测到死锁后，需要及时处理。', '北华小研', 'manual', '{\"topic\": \"死锁检测\", \"keywords\": [\"资源分配图\", \"化简法\", \"孤立节点\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d80355a-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 690, '死锁解除的常用方法有两种：1. 资源剥夺：从一个或多个死锁进程中剥夺足够的资源，分配给其他死锁进程，使其能继续执行；2. 进程撤销：撤销一个或多个死锁进程，释放其占有的资源。撤销策略可以是撤销代价最小的进程（如优先级最低、运行时间最短的进程），或逐步撤销直到死锁解除。', '北华小研', 'auto', '{\"topic\": \"死锁解除\", \"keywords\": [\"资源剥夺\", \"进程撤销\", \"代价最小\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d803607-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 750, '我们来对比一下四种处理策略：预防死锁简单易行，但资源利用率低；避免死锁资源利用率较高，但算法复杂，仅适用于资源类型少、进程数量少的系统；检测和解除死锁资源利用率最高，但检测算法开销大，且撤销进程可能导致数据丢失。实际应用中，需要根据系统特点选择合适的策略。', '北华小研', 'manual', '{\"topic\": \"策略对比\", \"keywords\": [\"资源利用率\", \"算法复杂度\", \"适用场景\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d8058f3-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 840, '在实际的操作系统中，死锁处理策略往往是多种方法的结合。比如Windows系统采用的是\"预防+检测+解除\"的混合策略：通过资源分配策略预防部分死锁，同时定期检测死锁，当检测到死锁时，通过结束进程或重启系统来解除死锁。而Linux系统则更倾向于\"避免+检测\"，通过合理的资源分配避免死锁，同时提供死锁检测工具（如ps、top命令）帮助管理员排查死锁。', '北华小研', 'auto', '{\"topic\": \"实际系统处理\", \"keywords\": [\"Windows\", \"Linux\", \"混合策略\", \"检测工具\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d8059b8-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 930, '除了操作系统层面的处理，作为开发者，我们也可以在程序设计中避免死锁。比如：按固定顺序申请资源（如先申请CPU，再申请内存，最后申请I/O设备）；避免长时间占用资源（如及时释放数据库连接、文件句柄等）；设置超时机制（当进程等待资源超过一定时间后，自动放弃等待，释放已占有资源）。', '北华小研', 'manual', '{\"topic\": \"避免技巧\", \"keywords\": [\"固定顺序\", \"及时释放\", \"超时机制\"]}', '2025-11-19 18:58:00');
INSERT INTO `digital_scripts` VALUES ('9d805ac0-c536-11f0-bbfe-d4939027e4ff', '8959e440-c534-11f0-bbfe-d4939027e4ff', 990, '今天我们系统学习了死锁的定义、示例、必要条件、处理策略，以及实际系统中的处理方法和程序设计中的避免技巧。死锁是操作系统并发管理的重要知识点，希望大家能灵活运用。下节课我们将学习内存管理的核心技术——分页存储管理，同学们再见！', '北华小研', 'manual', '{\"topic\": \"课程总结\", \"emotion\": \"friendly\", \"keywords\": [\"并发管理\", \"分页存储管理\"], \"next_lesson\": \"分页存储管理\"}', '2025-11-19 18:58:00');

-- ----------------------------
-- Table structure for learning_records
-- ----------------------------
DROP TABLE IF EXISTS `learning_records`;
CREATE TABLE `learning_records`  (
  `id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'uuid()',
  `user_id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `section_id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `progress` double NOT NULL,
  `completed` tinyint(1) NOT NULL DEFAULT 0,
  `updated_at` datetime(0) NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP(0),
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `uq_user_section`(`user_id`, `section_id`) USING BTREE,
  INDEX `fk_learning_section`(`section_id`) USING BTREE,
  CONSTRAINT `fk_learning_section` FOREIGN KEY (`section_id`) REFERENCES `course_sections` (`id`) ON DELETE CASCADE ON UPDATE RESTRICT,
  CONSTRAINT `fk_learning_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE RESTRICT
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_unicode_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of learning_records
-- ----------------------------
INSERT INTO `learning_records` VALUES ('9b341971-55a6-4af6-b1ea-4c7380723a2e', 'f0d606b7-c247-40a3-92f7-daeb286d2bcb', '48d7547b-c52f-11f0-bbfe-d4939027e4ff', 0.9845093548387097, 0, '2025-11-19 10:54:25');
INSERT INTO `learning_records` VALUES ('e326ee16-910d-4462-a396-23b50bef68f1', 'f0d606b7-c247-40a3-92f7-daeb286d2bcb', '276ea3df-bfc7-11f0-a078-d4939027e4ff', 1, 1, '2025-11-14 11:25:39');

-- ----------------------------
-- Table structure for user_courses
-- ----------------------------
DROP TABLE IF EXISTS `user_courses`;
CREATE TABLE `user_courses`  (
  `id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'uuid()',
  `user_id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `course_id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `status` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `joined_at` datetime(0) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `uq_user_course`(`user_id`, `course_id`) USING BTREE,
  INDEX `fk_user_courses_course`(`course_id`) USING BTREE,
  CONSTRAINT `fk_user_courses_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE CASCADE ON UPDATE RESTRICT,
  CONSTRAINT `fk_user_courses_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE RESTRICT
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_unicode_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of user_courses
-- ----------------------------
INSERT INTO `user_courses` VALUES ('83a16e4d-498c-4344-99f0-4d815cc2cc37', 'f0d606b7-c247-40a3-92f7-daeb286d2bcb', 'ef0884f8-c52e-11f0-bbfe-d4939027e4ff', 'IN_PROGRESS', '2025-11-19 10:54:17');
INSERT INTO `user_courses` VALUES ('daa8a388-4717-442d-ab21-d335b425cf6f', 'f0d606b7-c247-40a3-92f7-daeb286d2bcb', 'cfc23b28-bfb9-11f0-a078-d4939027e4ff', 'IN_PROGRESS', '2025-11-12 12:35:05');

-- ----------------------------
-- Table structure for users
-- ----------------------------
DROP TABLE IF EXISTS `users`;
CREATE TABLE `users`  (
  `id` char(36) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'uuid()',
  `email` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `password_hash` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `nickname` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `created_at` datetime(0) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `email`(`email`) USING BTREE
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_unicode_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of users
-- ----------------------------
INSERT INTO `users` VALUES ('f0d606b7-c247-40a3-92f7-daeb286d2bcb', '2166274845@qq.com', '$2a$10$AJBAxeq43YQTD/VAZO26duGaXnN4P4ueRkwfFZ3ssuT6mkc27alZu', '文娱韩', '2025-11-12 11:18:15');

SET FOREIGN_KEY_CHECKS = 1;
