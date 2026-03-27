"""
Unit tests for ProjectAnalyzer module.
"""

import os
import json
import unittest
import shutil
from unittest.mock import patch, MagicMock
from core.analyzer import ProjectAnalyzer


class TestProjectAnalyzer(unittest.TestCase):
    """Test cases for ProjectAnalyzer class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = './test_laravel'
        os.makedirs(self.test_dir, exist_ok=True)
        
        # Create mock composer.json
        self.composer_data = {
            'name': 'test/laravel-project',
            'require': {
                'php': '^8.2',
                'laravel/framework': '^10.0',
                'intervention/image': '^2.7'
            }
        }
        
        with open(os.path.join(self.test_dir, 'composer.json'), 'w') as f:
            json.dump(self.composer_data, f)
        
        # Create mock .env
        env_content = """
APP_ENV=local
DB_CONNECTION=mysql
DB_HOST=127.0.0.1
DB_PORT=3306
DB_DATABASE=laravel
DB_USERNAME=root
DB_PASSWORD=root
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
"""
        with open(os.path.join(self.test_dir, '.env'), 'w') as f:
            f.write(env_content)
        
        # Create artisan file
        with open(os.path.join(self.test_dir, 'artisan'), 'w') as f:
            f.write('#!/usr/bin/env php')
        
        self.analyzer = ProjectAnalyzer(self.test_dir)
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def test_scan_detects_laravel(self):
        """Test that analyzer detects Laravel project."""
        config = self.analyzer.scan()
        self.assertTrue(config['is_laravel'])
    
    def test_scan_detects_php_version(self):
        """Test that analyzer detects PHP version."""
        config = self.analyzer.scan()
        self.assertEqual(config['php_version'], '8.2')
    
    def test_scan_detects_database(self):
        """Test that analyzer detects database driver."""
        config = self.analyzer.scan()
        self.assertEqual(config['db_driver'], 'mysql')
    
    def test_scan_detects_redis(self):
        """Test that analyzer detects Redis configuration."""
        config = self.analyzer.scan()
        self.assertTrue(config['has_redis'])
    
    def test_scan_detects_extensions(self):
        """Test that analyzer detects required extensions."""
        config = self.analyzer.scan()
        self.assertIn('gd', config['extensions'])
        self.assertIn('pdo_mysql', config['extensions'])


if __name__ == '__main__':
    unittest.main()
