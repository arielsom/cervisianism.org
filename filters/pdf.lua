
function Div(el)
    if not el.classes:includes("included") then
        return nil
    end

    local label

    if el.classes:includes("techniques") then
        label = "TECHNIQUE"
    elseif el.classes:includes("exercises") then
        label = "EXERCISE"
    else
        return nil
    end

    local blocks = pandoc.List()

    blocks:insert(pandoc.RawBlock(
        "latex",
        "\\begin{technologybox}{" .. label .. "}"
    ))

    blocks:extend(el.content)

    blocks:insert(pandoc.RawBlock(
        "latex",
        "\\end{technologybox}"
    ))

    return blocks
end
