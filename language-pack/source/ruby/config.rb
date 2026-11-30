MRuby::Build.new do |conf|
  conf.toolchain :gcc
  conf.gembox 'default'
end

MRuby::CrossBuild.new('android') do |conf|
  tools = ENV.fetch('SHOWDOWN_NDK_BIN')
  conf.toolchain :clang
  conf.cc.command = File.join(tools, 'aarch64-linux-android26-clang')
  conf.cxx.command = File.join(tools, 'aarch64-linux-android26-clang++')
  conf.archiver.command = File.join(tools, 'llvm-ar')
  conf.linker.command = conf.cc.command
  conf.cc.flags << ['-fPIC', '-O2', '-ffunction-sections', '-fdata-sections']
  conf.bins = []
  conf.gem core: 'mruby-pack'
  conf.gem core: 'mruby-string-ext'
end
