"""Generate two pointer-free layouts from installed ROS IDL. Reject unsupported field types."""
import sys
from pathlib import Path
from rosidl_parser import definition as d
from rosidl_parser.parser import parse_idl_string

out = open(sys.argv[1], 'w')
seen = set()
def emit(text):
    print(text, file=out)

def field(t):
    if isinstance(t,d.BasicType):
        return {'octet':'uint8_t','uint8':'uint8_t','double':'double','int32':'int32_t','uint32':'uint32_t','long':'int32_t','unsigned long':'uint32_t'}[t.typename]
    if isinstance(t,d.UnboundedString):
        return 'Relative<char>'
    if isinstance(t,d.UnboundedSequence):
        return 'Relative<' + field(t.value_type) + '>'
    if isinstance(t,d.NamespacedType):
        return record(*t.namespaced_name())
    raise TypeError(t)

def record(pkg,kind,name):
    real='::'.join([pkg,kind,name])
    local='_'.join([pkg,name])
    if real in seen:
        return local
    path=Path('/opt/ros/lyrical/share')/pkg/kind/(name+'.idl')
    msg,=parse_idl_string(path.read_text()).get_elements_of_type(d.Message)
    struct=msg.structure
    assert struct.namespaced_type.name==name
    fields=[(field(m.type),m.name) for m in struct.members]
    emit('struct '+local+' {')
    for tp,key in fields: emit(f'  {tp} {key};')
    emit('};')
    emit(f'static_assert(std::is_trivially_copyable_v<{local}>);')
    emit(f'void pack(Arena& a, {local}& dest, const {real}& src) {{')
    for _,key in fields: emit(f'  pack(a,dest.{key},src.{key});')
    emit('}')
    emit(f'void unpack(const View& a, {real}& dest, const {local}& src) {{')
    for _,key in fields: emit(f'  unpack(a,dest.{key},src.{key});')
    emit('}')
    seen.add(real)
    return local

record('nav_msgs','msg','Path')
record('diagnostic_msgs','msg','DiagnosticArray')
